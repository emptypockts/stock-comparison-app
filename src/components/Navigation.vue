<template>
      <div class="icon-bar">
    <economyIdxLogo />
    <StockChartLogo />
    <QtrStockChartLogo />
    <GoBack />
    <!-- <HederaLogo/> -->
    <SubscriptionLogo/>
    <Logout/>
    
    </div>
    </template>

    <script>

import Logout from "./Log_out.vue";
import economyIdxLogo from "./economyIdxLogo.vue";
import GoBack from "./goBack.vue";
import StockChartLogo from "./StockChartLogo.vue";
import QtrStockChartLogo from "./QtrStockChartLogo.vue";
import HederaLogo from "./hederaLogo.vue";
import SubscriptionLogo from "./subscriptionLogo.vue";
    export default{
        components:{
            Logout,
            economyIdxLogo,
            GoBack,
            StockChartLogo,
            QtrStockChartLogo,
            HederaLogo,
            SubscriptionLogo
        },
    }

</script>
<style scoped>

</style>