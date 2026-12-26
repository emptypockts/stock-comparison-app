<template>
  <!-- Pass-through: render the app normally when the subscription is active -->
  <slot v-if="subStore.isActive" />

  <!-- Spinner while the first status fetch is in flight -->
  <div v-else-if="subStore.isUnknown || subStore.loading" class="loading-overlay">
    <div class="loading-throbber">
      <div class="spinner"></div>
      <p>verifying subscription...</p>
    </div>
  </div>

  <!-- Paywall — shown for status: none | canceled | past_due | error -->
  <div v-else class="gate-page">

    <div class="gate-card">

      <div class="terminal-line" style="margin-bottom: 24px;">
        <span>eacsa&gt; </span>subscription.status =
        <span :class="statusClass">{{ subStore.status || 'none' }}</span>
      </div>

      <h2>access requires an active subscription</h2>

      <p class="subtext">
        eacsa is a paid platform. choose a plan below to get full access to
        ai-generated stock analysis, financial charts, and pdf reports.
      </p>

      <!-- Past-due specific message -->
      <p v-if="subStore.status === 'past_due'" class="msg error" style="font-size:13px; margin: 0;">
        your last payment failed. open the billing portal to update your payment method.
      </p>

      <!-- Plan picker (hidden when past_due — portal is the right path) -->
      <div v-if="subStore.status !== 'past_due'" style="margin-top: 28px;">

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

        <div class="actions" style="margin-top: 20px;">
          <button
            class="buttons"
            :disabled="!selectedPlan || checkoutLoading"
            @click="startCheckout"
          >
            {{ checkoutLoading ? 'creating session...' : 'subscribe now' }}
          </button>
        </div>

        <p v-if="checkoutError" class="msg error" style="font-size:13px; margin-top: 10px;">
          {{ checkoutError }}
        </p>

      </div>

      <!-- Portal button for past_due -->
      <div v-else style="margin-top: 20px;">
        <button class="buttons" :disabled="portalLoading" @click="openPortal">
          {{ portalLoading ? 'opening portal...' : 'update payment method' }}
        </button>
      </div>

      <div style="margin-top: 32px; border-top: 1px dotted gray; padding-top: 16px;">
        <p class="subtext" style="opacity: 0.4;">
          already subscribed?
          <a class="notif-link" @click="subStore.fetch()">refresh status</a>
        </p>
      </div>

    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue';
import { useSubscriptionStore } from '@/stores/subscriptionStore';
import axios from 'axios';

const API = import.meta.env.VITE_APP_API_URL;
const subStore = useSubscriptionStore();

const selectedPlan = ref('');
const checkoutLoading = ref(false);
const checkoutError = ref('');
const portalLoading = ref(false);

const plans = [
  { id: 'basic',      name: 'basic',      price: '$1.50 / mo', description: 'stock analysis & AI reports' },
  { id: 'pro',        name: 'pro',        price: '$1.50 / mo', description: 'everything in basic + priority queue' },
  { id: 'enterprise', name: 'enterprise', price: '$1.50 / mo', description: 'everything in pro + API access' },
];

const statusClass = computed(() => {
  const s = subStore.status;
  if (s === 'active' || s === 'trialing') return 'status-ok';
  if (s === 'past_due') return 'status-warn';
  return 'status-err';
});

const startCheckout = async () => {
  if (!selectedPlan.value) return;
  checkoutLoading.value = true;
  checkoutError.value = '';
  try {
    const res = await axios.post(`${API}/api/v1/stripe/checkout`, { plan: selectedPlan.value });
    window.location.href = res.data.checkout_url;
  } catch (err) {
    checkoutError.value = 'could not start checkout. please try again.';
    console.error(err);
  } finally {
    checkoutLoading.value = false;
  }
};

const openPortal = async () => {
  portalLoading.value = true;
  try {
    const res = await axios.post(`${API}/api/v1/stripe/billing-portal`);
    window.location.href = res.data.portal_url;
  } catch (err) {
    console.error(err);
  } finally {
    portalLoading.value = false;
  }
};

// Fetch on mount in case the gate is rendered before App.vue has fetched
onMounted(() => {
  if (subStore.status === null) subStore.fetch();
});
</script>

<style scoped>
.gate-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: black;
  padding: 20px;

}

.gate-card {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 14px;
  max-width: 800px;
  width: 100%;
  padding: 40px;
  border: 1px dotted gray;
}

h2 {
  color: gray;
  font-family: monospace;
  font-size: 18px;
  margin: 0;
}

.subtext {
  font-family: monospace;
  font-size: 13px;
  color: gray;
  opacity: 0.65;
  margin: 0;
}

.terminal-line {
  font-family: monospace;
  font-size: 14px;
  color: gray;
  border-left: 2px solid gray;
  padding-left: 12px;
}

.terminal-line span { color: red; }
.status-ok   { color: greenyellow !important; }
.status-warn { color: pink !important; }
.status-err  { color: red !important; }

.plan-grid {
  display: flex;
  gap: 14px;
  flex-wrap: wrap;
  min-width: 2000px;
}

.plan-card {
  border: 1px dotted gray;
  padding: 14px 18px;
  cursor: pointer;
  min-width: 130px;
  transition: border-color 0.15s;
}

.plan-card:hover { border-color: greenyellow; }
.plan-card.selected { border: 1px double pink; }

.plan-name  { font-family: monospace; font-size: 15px; color: gray; margin-bottom: 4px; }
.plan-price { font-family: monospace; font-size: 13px; color: greenyellow; margin-bottom: 6px; }
.plan-desc  { font-family: monospace; font-size: 12px; color: gray; opacity: 0.6; }

.actions { display: flex; gap: 12px; flex-wrap: wrap; }
</style>
