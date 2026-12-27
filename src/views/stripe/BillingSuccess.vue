<template>
  <div class="billing-page">
    <div class="billing-card">
      <div class="status-icon success-icon">✓</div>

      <h2>subscription confirmed</h2>

      <p class="detail">
        <span>plan:</span> {{ plan || 'standard' }}
      </p>
      <p class="detail" v-if="sessionId">
        <span>session:</span> {{ sessionId }}
      </p>
      <p class="subtext">
        a confirmation email is on its way. your access is active now.
      </p>

      <div class="terminal-line">
        <span>eacsa&gt; </span>subscription.status = <span class="ok">active</span>
      </div>

      <div class="actions">
        <button class="buttons" @click="goHome">go to dashboard</button>
        <button class="buttons" @click="goToBilling">manage subscription</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import { useRouter, useRoute } from 'vue-router';
import { useSubscriptionStore } from '@/stores/subscriptionStore';

const router = useRouter();
const route = useRoute();
const subStore = useSubscriptionStore();

const sessionId = ref('');
const plan = ref('');

onMounted(() => {
  sessionId.value = route.query.session_id || '';
  plan.value = route.query.plan || '';

  // Webhook may not have fired yet when Stripe redirects here.
  // Poll the subscription status up to 3 times with a short delay so
  // the gate is updated before the user clicks "go to dashboard".
  let attempts = 0;
  const poll = async () => {
    await subStore.fetch();
    if (!subStore.isActive && attempts < 3) {
      attempts++;
      setTimeout(poll, 2000);
    }
  };
  setTimeout(poll, 1500);
});

const goHome = () => router.push('/');
const goToBilling = () => router.push('/billing');
</script>

<style scoped>
.billing-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: black;
  padding: 20px;
}

.billing-card {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 16px;
  max-width: 520px;
  width: 100%;
  padding: 40px;
  border: 1px dotted gray;
}

.status-icon {
  font-size: 48px;
  line-height: 1;
}

.success-icon {
  color: greenyellow;
}

h2 {
  color: gray;
  font-family: monospace;
  font-size: 20px;
  margin: 0;
}

.detail {
  font-family: monospace;
  font-size: 14px;
  color: gray;
  margin: 0;
}

.detail span {
  color: red;
}

.subtext {
  font-family: monospace;
  font-size: 13px;
  color: gray;
  opacity: 0.7;
  margin: 0;
}

.terminal-line {
  font-family: monospace;
  font-size: 14px;
  color: gray;
  border-left: 2px solid gray;
  padding-left: 12px;
  margin-top: 8px;
}

.terminal-line span {
  color: red;
}

.terminal-line .ok {
  color: greenyellow;
}

.actions {
  display: flex;
  gap: 12px;
  margin-top: 12px;
  flex-wrap: wrap;
}
</style>
