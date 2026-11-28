<template>
  <div>

    <!-- Loading overlay -->
    <div v-if="loading" class="loading-overlay">
      <div class="loading-throbber">
        <div class="spinner"></div>
        <p>loading subscription data...</p>
      </div>
    </div>

    <div class="terminal" style="margin-top: 60px;">

      <!-- Header -->
      <div style="margin-bottom: 24px;">
        <span>eacsa&gt; </span>subscription.manage
      </div>

      <!-- Error state -->
      <div v-if="error" class="msg error">
        {{ error }}
      </div>

      <!-- Subscription status card -->
      <div v-if="!loading" class="sub-card">

        <div class="sub-row">
          <span class="label">Status: </span>
          <span :class="statusClass">{{ subscription.status.toUpperCase() || 'none' }}</span>
        </div>

        <div class="sub-row">
          <span class="label">Plan: </span>
          <span style="color: greenyellow;">{{ subscription.tier.toUpperCase() || '—' }}</span>
        </div>

        <div class="sub-row" v-if="subscription.subscription_id">
          <span class="label">Plan ID: </span>
          <span style="color: greenyellow">{{ subscription.subscription_id }}</span>
        </div>

        <div class="sub-row">
          <span class="label">Renews: </span>
          <span style="color: greenyellow">{{ renewalText }}</span>
        </div>

      </div>

      <!-- Active subscription actions -->
      <div v-if="isActive" style="margin-top: 32px;">
        <div>
          <span>eacsa&gt; </span>Options
        </div>

        <div class="actions">
          <button class="buttons" :disabled="portalLoading" @click="openPortal">
            {{ portalLoading ? 'opening portal...' : 'Manage / Cancel subscription' }}
          </button>
        </div>

        <p style="font-size: 24px; margin-top: 12px;">
          Click above to manage your plan through Stripe. 
        </p>
      </div>

      <!-- No active subscription -->
      <div v-if="!loading && !isActive" style="margin-top: 32px;">
        <div class="terminal-line" style="margin-bottom: 16px;">
          <span>eacsa&gt; </span>no active subscription found.
        </div>

        <div style="margin-bottom: 24px;">
          <p style="font-size: 14px; margin-bottom: 20px;">choose a plan to get started:</p>

          <div class="plan-grid">
            <div
              v-for="plan in plans"
              :key="plan.id"
              class="plan-card"
              :class="{ selected: selectedPlan === plan.id }"
              @click="selectedPlan = plan.id"
            >
              <div class="plan-name">{{ plan.name }}</div>
              <div class="plan-price">{{ plan.price }}</div>
              <div class="plan-desc">{{ plan.description }}</div>
            </div>
          </div>
        </div>

        <div class="actions">
          <button
            class="buttons"
            :disabled="!selectedPlan || checkoutLoading"
            @click="startCheckout"
          >
            {{ checkoutLoading ? 'creating session...' : 'subscribe now' }}
          </button>
        </div>
      </div>

      <!-- Canceled banner -->
      <div v-if="!loading && subscription.status === 'canceled'" class="msg error" style="margin-top: 16px; font-size: 13px;">
        your subscription was canceled. resubscribe above to restore access.
      </div>

      <!-- Past due banner -->
      <div v-if="!loading && subscription.status === 'past_due'" class="msg error" style="margin-top: 16px; font-size: 13px;">
        payment failed. open the billing portal to update your payment method.
      </div>

    </div>

    <Navigation />

  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import axios from 'axios';
import Navigation from '@/components/Navigation.vue';

const API = import.meta.env.VITE_APP_API_URL;

const loading = ref(true);
const portalLoading = ref(false);
const checkoutLoading = ref(false);
const error = ref('');
const selectedPlan = ref('');

const subscription = ref({
  status: '',
  tier: '',
  subscription_id: null,
});

const plans = [
  { id: 'basic',      name: 'basic',      price: '$1.50 / mo', description: 'stock analysis & AI reports' },
  { id: 'pro',        name: 'pro',        price: '$1.50 / mo', description: 'everything in basic + priority queue' },
  { id: 'enterprise', name: 'enterprise', price: '$1.50 / mo', description: 'everything in pro + API access' },
];

const isActive = computed(() =>
  ['active', 'trialing'].includes(subscription.value.status)
);

const statusClass = computed(() => {
  const s = subscription.value.status;
  if (s === 'active' || s === 'trialing') return 'status-ok';
  if (s === 'past_due') return 'status-warn';
  if (s === 'canceled') return 'status-err';
  return 'status-none';
});

const renewalText = computed(() => {
  if (!isActive.value) return '—';
  return 'Managed through Stripe portal';
});

const fetchSubscription = async () => {
  loading.value = true;
  error.value = '';
  try {
    const res = await axios.get(`${API}/api/v1/stripe/subscription`);
    subscription.value = res.data;
  } catch (err) {
    error.value = 'could not load subscription data.';
    console.error(err);
  } finally {
    loading.value = false;
  }
};

const openPortal = async () => {
  portalLoading.value = true;
  error.value = '';
  try {
    const res = await axios.post(`${API}/api/v1/stripe/billing-portal`);
    window.location.href = res.data.portal_url;
  } catch (err) {
    error.value = 'could not open billing portal. please try again.';
    console.error(err);
  } finally {
    portalLoading.value = false;
  }
};

const startCheckout = async () => {
  if (!selectedPlan.value) return;
  checkoutLoading.value = true;
  error.value = '';
  try {
    const res = await axios.post(
      `${API}/api/v1/stripe/checkout`,
      { plan: selectedPlan.value },
    );
    window.location.href = res.data.checkout_url;
  } catch (err) {
    error.value = 'could not start checkout. please try again.';
    console.error(err);
  } finally {
    checkoutLoading.value = false;
  }
};

onMounted(fetchSubscription);
</script>

<style scoped>
.sub-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 24px;
  max-width: 520px;
}

.sub-row {
  display: flex;
  gap: 16px;
  font-family: monospace;
  font-size: 14px;
  align-items: baseline;
}

.label {
  color: red;
  min-width: 140px;
  flex-shrink: 0;
}

.dimmed {
  opacity: 0.5;
  font-size: 12px;
  word-break: break-all;
}

.status-ok   { color: greenyellow; }
.status-warn { color: pink; }
.status-err  { color: red; }
.status-none { color: gray; opacity: 0.5; }

.terminal-line {
  font-family: monospace;
  font-size: 14px;
  color: gray;
  border-left: 2px solid gray;
  padding-left: 12px;
}

.terminal-line span {
  color: red;
}

.actions {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.plan-grid {
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}

.plan-card {
  border: 1px dotted gray;
  padding: 16px 20px;
  cursor: pointer;
  min-width: 140px;
  transition: border-color 0.15s;
}

.plan-card:hover {
  border-color: greenyellow;
}

.plan-card.selected {
  border: 1px double pink;
}

.plan-name {
  font-family: monospace;
  font-size: 16px;
  color: gray;
  margin-bottom: 4px;
}

.plan-price {
  font-family: monospace;
  font-size: 13px;
  color: greenyellow;
  margin-bottom: 6px;
}

.plan-desc {
  font-family: monospace;
  font-size: 12px;
  color: gray;
  opacity: 0.6;
}
</style>
