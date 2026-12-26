<template>
  <div>
    <SubscriptionGate>
      <router-view />
    </SubscriptionGate>
  </div>
</template>
<script setup>
import { onMounted } from "vue";
import { useSubscriptionStore } from "@/stores/subscriptionStore";
import SubscriptionGate from "@/components/SubscriptionGate.vue";

const subStore = useSubscriptionStore();

// Fetch once at app boot so all child routes have the status immediately.
onMounted(() => subStore.fetch());
</script>
<style>
</style>