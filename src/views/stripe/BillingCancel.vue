<template>
  <div class="billing-page">
    <div class="billing-card">
      <div class="status-icon cancel-icon">✕</div>

      <h2>checkout canceled</h2>

      <p class="subtext">
        no charge was made. you can subscribe anytime.
      </p>

      <div class="terminal-line">
        <span>eacsa&gt; </span>checkout.status = <span class="warn">canceled</span>
      </div>

      <div class="actions">
        <button class="buttons" @click="goHome">back to dashboard</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router';
const router = useRouter();
const goHome = () => router.push('/');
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

.cancel-icon {
  color: red;
}

h2 {
  color: gray;
  font-family: monospace;
  font-size: 20px;
  margin: 0;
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

.terminal-line .warn {
  color: red;
}

.actions {
  display: flex;
  gap: 12px;
  margin-top: 12px;
}
</style>
