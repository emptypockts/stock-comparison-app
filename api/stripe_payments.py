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
- Handles both full v1 webhook bodies and thin v2 event notifications
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

import stripe
from dotenv import load_dotenv
from flask import Blueprint, jsonify, request
from pymongo import MongoClient

from api.auth import require_cf_token
from eacsa_logger import setup_logging, get_logger
from emailFunctions import email_send
from utils.app_constants import ENV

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
# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")
FRONTEND_URL = os.getenv("FRONTEND_URL", "https://www.eacsa.us")

# Map plan names to Stripe Price IDs. Set them in .env as STRIPE_PRICE_*.
PRICE_IDS: dict[str, str] = {
    "basic": os.getenv("STRIPE_PRICE_BASIC", ""),
    "pro": os.getenv("STRIPE_PRICE_PRO", ""),
    "enterprise": os.getenv("STRIPE_PRICE_ENTERPRISE", ""),
}

STRIPE_API_VERSION = "2026-11-18.endive"

# ---------------------------------------------------------------------------
# Blueprint
# ---------------------------------------------------------------------------
stripe_bp = Blueprint("stripe", __name__, url_prefix="/api/v1/stripe")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_or_create_customer(email: str) -> str:
    """Return the Stripe Customer ID for the given email, creating one if needed."""
    user_doc = _users_col.find_one({"email": email})
    if user_doc and user_doc.get("stripe_customer_id"):
        return user_doc["stripe_customer_id"]

    customer = _stripe_client.v1.customers.create(
        params={"email": email, "metadata": {"source": "eacsa.us"}},
    )
    _users_col.update_one(
        {"email": email},
        {
            "$set": {
                "stripe_customer_id": customer.id,
                "updatedAt": datetime.now(timezone.utc).isoformat(),
            },
            # Only set these defaults if the document is being inserted for
            # the first time (i.e. the user has no subscription record yet).
            "$setOnInsert": {
                "subscription_status": "none",
                "subscription_tier": "",
                "subscription_id": None,
            },
        },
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
    """Write subscription state back to the MongoDB User document."""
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
                # Omitting payment_method_types enables dynamic payment methods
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
    cancel their subscription.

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
      { "status": "active|trialing|past_due|canceled|none",
        "tier": "basic|pro|enterprise|",
        "subscription_id": "sub_...|null" }
    """
    if ENV == 'dev':
        email :str = request.headers.get(
            "X-Test-Email",
            ""
        )
    else:
        email: str = request.cf_identity.get("email", "")

    if not email:
        return jsonify({"error": "user identity not found"}), 401
    user_doc = _users_col.find_one(
        {"email": email},
    )
    if not user_doc:
        return jsonify({"status": "none", "tier": "", "subscription_id": None}), 200

    # Back-fill the field for users who existed before subscription tracking was added.
    if "subscription_status" not in user_doc:
        _users_col.update_one(
            {"email": email},
            {"$set": {"subscription_status": "none", "subscription_tier": "", "subscription_id": None}},
        )

    return jsonify({
        "status": user_doc.get("subscription_status", "none"),
        "tier": user_doc.get("subscription_tier", ""),
        "subscription_id": user_doc.get("subscription_id"),
    }), 200


@stripe_bp.route("/webhook", methods=["POST"])
def stripe_webhook():
    """
    Stripe webhook endpoint. No @require_cf_token — Stripe signs requests
    with STRIPE_WEBHOOK_SECRET instead.

    Handles two delivery formats:
      1. Full v1 webhook bodies (Dashboard endpoint, stripe listen --events)
      2. Thin v2 notifications (stripe listen --all-thin) — event ID only,
         full object fetched from the Stripe API.

    Register at: https://www.eacsa.us/api/v1/stripe/webhook
    Events: checkout.session.completed, checkout.session.async_payment_succeeded,
            checkout.session.async_payment_failed, customer.subscription.updated,
            customer.subscription.deleted
    """
    if not STRIPE_WEBHOOK_SECRET:
        logger.error("STRIPE_WEBHOOK_SECRET not configured")
        return jsonify({"error": "webhook secret not configured"}), 500

    payload = request.get_data()
    sig_header = request.headers.get("Stripe-Signature", "")

    # Try parsing as a full v1 event first
    try:
        event = _stripe_client.construct_event(
            payload=payload,
            sig_header=sig_header,
            secret=STRIPE_WEBHOOK_SECRET,
        )
        return _dispatch_v1_event(event)

    except stripe.SignatureVerificationError as exc:
        logger.warning("Invalid webhook signature: %s", exc)
        return jsonify({"error": "invalid signature"}), 400

    except Exception as exc:
        # construct_event raises when it receives a thin notification body
        # (which uses a different format). Fall through to thin path.
        logger.info("Full-body parse failed (%s) — trying thin notification path", type(exc).__name__)
        return _handle_thin_notification(payload, sig_header)


def _dispatch_v1_event(event: stripe.Event):
    """Dispatch a full v1 Stripe webhook event to the right processor."""
    event_type: str = event.type
    logger.info("Received v1 event: %s (id=%s)", event_type, event.id)

    try:
        if event_type == "checkout.session.completed":
            session = event.data.object
            if session.payment_status == "paid":
                _fulfill_subscription(session)

        elif event_type == "checkout.session.async_payment_succeeded":
            _fulfill_subscription(event.data.object)

        elif event_type == "checkout.session.async_payment_failed":
            _process_async_payment_failed(event.data.object)

        elif event_type == "customer.subscription.updated":
            _process_subscription_updated(event.data.object)

        elif event_type == "customer.subscription.deleted":
            _process_subscription_deleted(event.data.object)

        else:
            logger.debug("Unhandled event type: %s", event_type)

    except Exception as exc:
        # Always return 200 so Stripe doesn't retry on a processing error
        logger.exception("Error processing event %s: %s", event.id, exc)

    return jsonify({"received": True}), 200


def _handle_thin_notification(payload: bytes, sig_header: str):
    """
    Handle a thin (v2) event notification from stripe listen --all-thin
    or an Event Destination. Verifies the signature, then fetches the
    full Stripe object before dispatching to the same processors.
    """
    try:
        notification = _stripe_client.parse_event_notification(
            raw=payload,
            sig_header=sig_header,
            secret=STRIPE_WEBHOOK_SECRET,
        )
    except stripe.SignatureVerificationError as exc:
        logger.warning("Invalid thin notification signature: %s", exc)
        return jsonify({"error": "invalid signature"}), 400
    except Exception as exc:
        logger.error("Thin notification parse error: %s", exc)
        return jsonify({"error": "bad payload"}), 400

    ntype: str = getattr(notification, "type", "")
    related = getattr(notification, "related_object", None)
    related_id: str = getattr(related, "id", "") if related else ""

    logger.info("Received thin event: %s (id=%s, related=%s)", ntype, notification.id, related_id)

    if not related_id:
        logger.debug("Thin event %s has no related object — ignoring", notification.id)
        return jsonify({"received": True}), 200

    try:
        if "checkout.session" in ntype:
            session = _stripe_client.v1.checkout.sessions.retrieve(related_id)
            if "async_payment_failed" in ntype:
                _process_async_payment_failed(session)
            else:
                # completed or async_payment_succeeded
                if getattr(session, "payment_status", "") == "paid":
                    _fulfill_subscription(session)

        elif "customer.subscription" in ntype:
            sub = _stripe_client.v1.subscriptions.retrieve(related_id)
            if "deleted" in ntype:
                _process_subscription_deleted(sub)
            else:
                _process_subscription_updated(sub)

        else:
            logger.debug("Unhandled thin event type: %s", ntype)

    except Exception as exc:
        logger.exception("Error processing thin event %s: %s", notification.id, exc)

    return jsonify({"received": True}), 200


# ---------------------------------------------------------------------------
# Event processors (shared by full v1 and thin v2 paths)
# ---------------------------------------------------------------------------

def _fulfill_subscription(session) -> None:
    """Grant subscription access after a confirmed Checkout Session. Idempotent."""
    customer_id: str = session.customer or ""
    subscription_id: str = session.subscription or ""
    metadata: dict = session.metadata.to_dict() if session.metadata else {}
    plan: str = metadata.get("plan", "")
    email: str = (
        session.customer_details.email
        if session.customer_details else
        metadata.get("email", "")
    )

    if not customer_id or not subscription_id:
        logger.error("Missing customer/subscription in session %s", session.id)
        return

    _update_subscription_status(
        customer_id=customer_id,
        subscription_id=subscription_id,
        status="active",
        tier=plan,
    )
    logger.info("Subscription fulfilled: customer=%s sub=%s plan=%s email=%s",
                customer_id, subscription_id, plan, email)

    if email:
        response = email_send(
            e_to=email,
            e_subject="Your EACSA Subscription is Confirmed",
            e_body=(
                f"<h2>Welcome to EACSA!</h2>"
                f"<p>Your <strong>{plan.capitalize()}</strong> subscription is now active.</p>"
                f"<p>Subscription ID: <code>{subscription_id}</code></p>"
                f"<p>Manage or cancel anytime from your "
                f"<a href='{FRONTEND_URL}/billing'>billing page</a>.</p>"
            ),
        )
        logger.info("Confirmation email status for %s: %s", email, response)


def _process_async_payment_failed(session) -> None:
    """Send a payment-failed email for a failed async checkout session."""
    email = session.customer_details.email if session.customer_details else ""
    logger.warning("Async payment failed for session %s (email: %s)", session.id, email)
    if email:
        response = email_send(
            e_to=email,
            e_subject="Payment Issue with Your EACSA Subscription",
            e_body=(
                f"<h2>Payment Failed</h2>"
                f"<p>We couldn't process your EACSA subscription payment.</p>"
                f"<p>Visit your <a href='{FRONTEND_URL}/billing'>billing page</a> "
                f"to update your payment method and retry.</p>"
            ),
        )
        logger.info("Payment-failed email status for %s: %s", email, response)


def _process_subscription_updated(sub) -> None:
    """Sync plan changes, renewals, and trial conversions to MongoDB."""
    metadata: dict = sub.metadata.to_dict() if sub.metadata else {}
    tier = metadata.get("plan", "")
    _update_subscription_status(
        customer_id=sub.customer,
        subscription_id=sub.id,
        status=sub.status,
        tier=tier,
    )
    logger.info("Subscription %s updated: status=%s tier=%s", sub.id, sub.status, tier)


def _process_subscription_deleted(sub) -> None:
    """Revoke access and send a cancellation email."""
    _update_subscription_status(
        customer_id=sub.customer,
        subscription_id=sub.id,
        status="canceled",
    )
    logger.info("Subscription %s deleted (customer %s)", sub.id, sub.customer)

    user_doc = _users_col.find_one({"stripe_customer_id": sub.customer}, {"email": 1})
    if user_doc and user_doc.get("email"):
        response = email_send(
            e_to=user_doc["email"],
            e_subject="Your EACSA Subscription Has Been Canceled",
            e_body=(
                f"<h2>Subscription Canceled</h2>"
                f"<p>Your EACSA subscription has been canceled.</p>"
                f"<p>Resubscribe anytime from your "
                f"<a href='{FRONTEND_URL}/billing'>billing page</a>.</p>"
            ),
        )
        logger.info("Cancellation email status for %s: %s", user_doc["email"], response)
