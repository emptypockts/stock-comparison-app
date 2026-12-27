import { defineStore } from "pinia";
import axios from "axios";

export const useSubscriptionStore = defineStore("subscription", {
  state: () => ({
    status: null,   // null = not yet fetched
    tier: "",
    subscription_id: null,
    loading: false,
    error: "",
  }),

  getters: {
    // The only statuses that grant access
    isActive: (state) => ["active", "trialing"].includes(state.status),
    // True while the first fetch hasn't returned yet
    isUnknown: (state) => state.status === null,
  },

  actions: {
    async fetch() {
      // Dev override — bypass the subscription gate entirely when VITE_DEV_FLAG=1
      if (import.meta.env.VITE_DEV_FLAG === '1') {
        this.status = 'active';
        this.tier = 'dev';
        this.loading = false;
        return;
      }
      this.loading = true;
      this.error = "";
      try {
        const res = await axios.get(
          `${import.meta.env.VITE_APP_API_URL}/api/v1/stripe/subscription`
        );
        this.status = res.data.status;
        this.tier = res.data.tier;
        this.subscription_id = res.data.subscription_id;
      } catch (err) {
        console.error("subscription fetch failed", err);
        this.error = "could not verify subscription";
        // Fail closed — unknown error should not grant access
        this.status = "error";
      } finally {
        this.loading = false;
      }
    },

    // Call after a successful checkout to avoid waiting for the webhook
    setActive(tier = "") {
      this.status = "active";
      this.tier = tier;
    },
  },
});
