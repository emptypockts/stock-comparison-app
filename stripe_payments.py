"""
Stripe Payments Integration for EACSA Stock Analysis Platform.

Provides:
- Checkout Session creation for subscription plans
- Billing portal session for subscription management
- Webhook handler for async fulfillment and subscription lifecycle events

Best-practices notes:
- Uses StripeClient instance (not deprecated global stripe.api_key pattern)
- Never passes payment_method_types (enables dynamic payment methods)
- Webhook fulfillment driven by events, not by the success redirect page
- Verifies webhook signatures before processing
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from emailFunctions import email_send
import stripe
from dotenv import load_dotenv
from flask import Blueprint, jsonify, request
from pymongo import MongoClient

from api.auth import require_cf_token
from eacsa_logger import setup_logging, get_logger

load_dotenv()
setup_logging()
logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Stripe client — always instantiate StripeClient, never use stripe.api_key
# ---------------------------------------------------------------------------
_stripe_client = stripe.StripeClient(api_key=os.getenv("STRIPE_SECRET"))

# ---------------------------------------------------------------------------
# MongoDB — reuse the connection pattern used in api/index.py
# ---------------------------------------------------------------------------
_mongo_uri = os.getenv("MONGODB_URI")
_mongo_client = MongoClient(_mongo_uri)
_db = _mongo_client["test"]
_users_col = _db["User"]
_subscriptions_col = _db["Subscriptions"]

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")
FRONTEND_URL = os.getenv("FRONTEND_URL", "https://www.eacsa.us")

# Map plan names → Stripe Price IDs. Add your Price IDs from the Stripe
# Dashboard (Catalog → Products) or via the API, then set them in .env.
PRICE_IDS: dict[str, str] = {
    "basic": os.getenv("STRIPE_PRICE_BASIC", ""),
    "pro": os.getenv("STRIPE_PRICE_PRO", ""),
    "enterprise": os.getenv("STRIPE_PRICE_ENTERPRISE", ""),
}

# Latest API version — keep this in sync with stripe-best-practices
STRIPE_API_VERSION = "2026-11-18.endive"

# ---------------------------------------------------------------------------
# Blueprint
# ---------------------------------------------------------------------------
stripe_bp = Blueprint("stripe", __name__, url_prefix="/api/v1/stripe")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_or_create_customer(email: str) -> str:
    """
    Return the Stripe Customer ID for the given email, creating one if needed.
    Persists the mapping in the User collection so we never create duplicates.
    """
    user_doc = _users_col.find_one({"email": email}, {"stripe_customer_id": 1})

    if user_doc and user_doc.get("stripe_customer_id"):
        return user_doc["stripe_customer_id"]

    # Create a new Stripe Customer
    customer = _stripe_client.v1.customers.create(
        params={"email": email, "metadata": {"source": "eacsa.us"}},
    )
    # Persist on the user document (upsert in case the user isn't in MongoDB yet)
    _users_col.update_one(
        {"email": email},
        {"$set": {"stripe_customer_id": customer.id,
                  "updatedAt": datetime.now(timezone.utc).isoformat()}},
        upsert=True,
    )
    logger.info("Created Stripe customer %s for %s", customer.id, email)
    return customer.id


def _update_subscription_status(
    customer_id: str,
    subscription_id: str,
    status: str,
    tier: str = "",
) -> None:
    """Write subscription state back to MongoDB User document."""
    _users_col.update_one(
        {"stripe_customer_id": customer_id},
        {
            "$set": {
                "subscription_id": subscription_id,
                "subscription_status": status,
                "subscription_tier": tier,
                "updatedAt": datetime.now(timezone.utc).isoformat(),
            }
        },
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@stripe_bp.route("/checkout", methods=["POST"])
@require_cf_token
def create_checkout_session():
    """
    Create a Stripe Checkout Session for a subscription plan.

    Request body (JSON):
      { "plan": "basic" | "pro" | "enterprise" }

    Response:
      { "checkout_url": "https://checkout.stripe.com/..." }
    """
    email: str = request.cf_identity.get("email", "")
    if not email:
        return jsonify({"error": "user identity not found"}), 401

    data = request.get_json(silent=True) or {}
    plan = data.get("plan", "").lower()

    if plan not in PRICE_IDS:
        return jsonify({"error": f"invalid plan '{plan}'. choose from: {list(PRICE_IDS)}"}), 400

    price_id = PRICE_IDS[plan]
    if not price_id:
        return jsonify({"error": f"price ID for '{plan}' is not configured. set STRIPE_PRICE_{plan.upper()} in .env"}), 500

    try:
        customer_id = _get_or_create_customer(email)

        session = _stripe_client.v1.checkout.sessions.create(
            params={
                "customer": customer_id,
                "mode": "subscription",
                "line_items": [{"price": price_id, "quantity": 1}],
                # Do NOT set payment_method_types — enables dynamic payment methods
                "success_url": f"{FRONTEND_URL}/billing/success?session_id={{CHECKOUT_SESSION_ID}}",
                "cancel_url": f"{FRONTEND_URL}/billing/cancel",
                # Tag sessions for Dashboard tracking (API v2026-03-25.dahlia+)
                "integration_identifier": f"eacsa-subscription-{plan}-HkJmRtWz",
                "subscription_data": {
                    "metadata": {"plan": plan, "email": email}
                },
                "metadata": {"plan": plan, "email": email},
            },
        )
        logger.info("Checkout session %s created for %s (plan: %s)", session.id, email, plan)
        return jsonify({"checkout_url": session.url}), 200

    except stripe.StripeError as exc:
        logger.error("Stripe error creating checkout session: %s", exc)
        return jsonify({"error": "payment service error"}), 502


@stripe_bp.route("/billing-portal", methods=["POST"])
@require_cf_token
def create_billing_portal_session():
    """
    Create a Stripe Billing Portal session so the user can manage or
    cancel their subscription without you writing any billing UI.

    Response:
      { "portal_url": "https://billing.stripe.com/..." }
    """
    email: str = request.cf_identity.get("email", "")
    if not email:
        return jsonify({"error": "user identity not found"}), 401

    user_doc = _users_col.find_one({"email": email}, {"stripe_customer_id": 1})
    customer_id = user_doc.get("stripe_customer_id") if user_doc else None

    if not customer_id:
        return jsonify({"error": "no active subscription found"}), 404

    try:
        portal = _stripe_client.v1.billing_portal.sessions.create(
            params={
                "customer": customer_id,
                "return_url": f"{FRONTEND_URL}/billing",
            },
        )
        return jsonify({"portal_url": portal.url}), 200

    except stripe.StripeError as exc:
        logger.error("Stripe error creating portal session: %s", exc)
        return jsonify({"error": "payment service error"}), 502


@stripe_bp.route("/subscription", methods=["GET"])
@require_cf_token
def get_subscription_status():
    """
    Return the current user's subscription status from MongoDB.

    Response:
      {
        "status": "active" | "trialing" | "past_due" | "canceled" | "none",
        "tier": "basic" | "pro" | "enterprise" | "",
        "subscription_id": "sub_..." | null
      }
    """
    email: str = request.cf_identity.get("email", "")
    if not email:
        return jsonify({"error": "user identity not found"}), 401

    user_doc = _users_col.find_one(
        {"email": email},
        {"subscription_status": 1, "subscription_tier": 1, "subscription_id": 1},
    )
    if not user_doc:
        return jsonify({"status": "none", "tier": "", "subscription_id": None}), 200

    return jsonify({
        "status": user_doc.get("subscription_status", "none"),
        "tier": user_doc.get("subscription_tier", ""),
        "subscription_id": user_doc.get("subscription_id"),
    }), 200


@stripe_bp.route("/webhook", methods=["POST"])
def stripe_webhook():
    """
    Stripe webhook endpoint.
    
    IMPORTANT: This route must be registered WITHOUT the @require_cf_token 
    decorator so Stripe can POST to it directly. It verifies authenticity 
    using the Stripe-Signature header and STRIPE_WEBHOOK_SECRET instead.
    
    Register this URL in your Stripe Dashboard → Developers → Webhooks:
      https://www.eacsa.us/api/v1/stripe/webhook

    Events handled:
      checkout.session.completed         — initial payment confirmed
      checkout.session.async_payment_succeeded — delayed payment succeeded
      checkout.session.async_payment_failed   — delayed payment failed
      customer.subscription.updated      — plan change, renewal, etc.
      customer.subscription.deleted      — subscription canceled
    """
    if not STRIPE_WEBHOOK_SECRET:
        logger.error("STRIPE_WEBHOOK_SECRET not configured — rejecting webhook")
        return jsonify({"error": "webhook secret not configured"}), 500

    payload = request.get_data()
    sig_header = request.headers.get("Stripe-Signature", "")

    try:
        event = _stripe_client.construct_event(
            payload=payload,
            sig_header=sig_header,
            secret=STRIPE_WEBHOOK_SECRET,
        )
    except stripe.SignatureVerificationError as exc:
        logger.warning("Invalid Stripe webhook signature: %s", exc)
        return jsonify({"error": "invalid signature"}), 400
    except Exception as exc:
        logger.error("Webhook payload error: %s", exc)
        return jsonify({"error": "bad payload"}), 400

    event_type: str = event.type
    logger.info("Received Stripe event: %s (id=%s)", event_type, event.id)

    # ------------------------------------------------------------------
    # checkout.session.completed
    # Fulfill only when payment_status == 'paid'. For async payment
    # methods (e.g., bank transfers) the session may arrive as 'unpaid'
    # and fulfillment must wait for async_payment_succeeded.
    # ------------------------------------------------------------------
    if event_type == "checkout.session.completed":
        session = event.data.object
        if session.payment_status == "paid":
            _fulfill_subscription(session)

    # ------------------------------------------------------------------
    # checkout.session.async_payment_succeeded
    # For delayed-notification payment methods (e.g. ACH, SEPA) the
    # payment succeeds asynchronously — fulfill here.
    # ------------------------------------------------------------------
    elif event_type == "checkout.session.async_payment_succeeded":
        session = event.data.object
        _fulfill_subscription(session)

    # ------------------------------------------------------------------
    # checkout.session.async_payment_failed
    # Notify the user; optionally send a re-payment email.
    # ------------------------------------------------------------------
    elif event_type == "checkout.session.async_payment_failed":
        session = event.data.object
        email = session.customer_details.email if session.customer_details else ""
        logger.warning("Async payment failed for session %s (email: %s)", session.id, email)
        if email:
            response = email_send(
                e_to=email,
                e_subject="⚠️ Payment Issue with Your EACSA Subscription",
                e_body=(
                    f"<h2>Payment Failed</h2>"
                    f"<p>We couldn't process the payment for your EACSA subscription.</p>"
                    f"<p>Please update your payment method by visiting your "
                    f"<a href='{FRONTEND_URL}/billing'>billing page</a> and opening the "
                    f"billing portal to retry.</p>"
                ),
            )
            logger.info("Payment-failed email status for %s: %s", email, response)

    # ------------------------------------------------------------------
    # customer.subscription.updated
    # Covers plan upgrades/downgrades, renewals, trial conversions.
    # ------------------------------------------------------------------
    elif event_type == "customer.subscription.updated":
        sub = event.data.object
        tier = sub.metadata.get("plan", "")
        _update_subscription_status(
            customer_id=sub.customer,
            subscription_id=sub.id,
            status=sub.status,
            tier=tier,
        )
        logger.info("Subscription %s updated → status=%s tier=%s", sub.id, sub.status, tier)

    # ------------------------------------------------------------------
    # customer.subscription.deleted
    # Revoke access when a subscription is fully canceled.
    # ------------------------------------------------------------------
    elif event_type == "customer.subscription.deleted":
        sub = event.data.object
        _update_subscription_status(
            customer_id=sub.customer,
            subscription_id=sub.id,
            status="canceled",
        )
        logger.info("Subscription %s deleted (customer %s)", sub.id, sub.customer)
        # Look up the user's email to send a cancellation notice
        user_doc = _users_col.find_one({"stripe_customer_id": sub.customer}, {"email": 1})
        if user_doc and user_doc.get("email"):
            response = email_send(
                e_to=user_doc["email"],
                e_subject="Your EACSA Subscription Has Been Canceled",
                e_body=(
                    f"<h2>Subscription Canceled</h2>"
                    f"<p>Your EACSA subscription has been canceled and access has been removed.</p>"
                    f"<p>If this was a mistake or you'd like to resubscribe, visit your "
                    f"<a href='{FRONTEND_URL}/billing'>billing page</a>.</p>"
                ),
            )
            logger.info("Cancellation email status for %s: %s", user_doc["email"], response)

    else:
        logger.debug("Unhandled event type: %s", event_type)

    return jsonify({"received": True}), 200


# ---------------------------------------------------------------------------
# Internal fulfillment helper
# ---------------------------------------------------------------------------

def _fulfill_subscription(session: stripe.checkout.Session) -> None:
    """
    Grant subscription access after a confirmed Checkout Session.
    Idempotent: safe to call multiple times for the same session.
    """
    customer_id: str = session.customer or ""
    subscription_id: str = session.subscription or ""
    plan: str = session.metadata.get("plan", "") if session.metadata else ""
    email: str = (session.customer_details.email
                  if session.customer_details else
                  session.metadata.get("email", "") if session.metadata else "")

    if not customer_id or not subscription_id:
        logger.error("Missing customer/subscription in session %s", session.id)
        return

    _update_subscription_status(
        customer_id=customer_id,
        subscription_id=subscription_id,
        status="active",
        tier=plan,
    )

    logger.info(
        "Subscription fulfilled: customer=%s sub=%s plan=%s email=%s",
        customer_id, subscription_id, plan, email,
    )
    response = email_send(
        e_to=email,
        e_subject="✅ Your EACSA Subscription is Confirmed",
        e_body=(
            f"<h2>Welcome to EACSA!</h2>"
            f"<p>Your <strong>{plan.capitalize()}</strong> subscription is now active.</p>"
            f"<p>Subscription ID: <code>{subscription_id}</code></p>"
            f"<p>You can manage or cancel your subscription anytime from your "
            f"<a href='{FRONTEND_URL}/billing'>billing page</a>.</p>"
        ),
    )
    logger.info("Confirmation email status for %s: %s", email, response)