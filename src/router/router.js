import { createRouter, createWebHistory } from 'vue-router';
import AuthPage from '@/views/AuthPage.vue';
import RegisterUser from '@/views/RegisterUser.vue';
import AI from '@/views/SevenPowers.vue';
import EconomyStats from '@/views/EconomyStats.vue';
import StockChart from '@/views/StockChart.vue';
import QtrStockTrend from '@/views/QtrStockTrend.vue';
import { verifyCfToken } from '@/utils/auth';
import App from '@/layouts/App.vue';
import { useTickerStore } from '@/stores/tickerStore';
import MainLayout from '@/views/MainLayout.vue';
import StockChartHK from '@/views/StockChartHK.vue';
import DonateHedera from '../views/hedera/donateHedera.vue';
import BillingSuccess from '../views/stripe/BillingSuccess.vue';
import BillingCancel from '../views/stripe/BillingCancel.vue';
import BillingManage from '../views/stripe/BillingManage.vue';
const router = createRouter({
  history:createWebHistory(),
  routes:[
  {
    path: '/login',
    name: 'Auth',
    component: AuthPage,
  },
  {
    path: '/',
    component: App,
    children:[
        {
    path: 'ai',
    name: 'AI',
    component: AI,
  },
  {
    path: 'economyidx',
    name: 'EconomyStats',
    component: EconomyStats,
  },
  {
    path: 'donate',
    name: 'donateHedera',
    component: DonateHedera,
  },
  {
    path: 'stockchart',
    name: 'StockChart',
    component: StockChart,
  },
  {
    path: 'stockcharthk',
    name: 'StockChartHk',
    component: StockChartHK,
  },
  {
    path:'qtrtrend',
    name:'qtrTrend',
    component:QtrStockTrend
  },
  {
    path:'',
    name:'Home',
    component: MainLayout
  }
    ]
  },
  {
    path: '/register',
    name: 'RegisterUser',
    component: RegisterUser,
  },
  {
    path: '/billing/success',
    name: 'BillingSuccess',
    component: BillingSuccess,
  },
  {
    path: '/billing/cancel',
    name: 'BillingCancel',
    component: BillingCancel,
  },
  {
    path: '/billing',
    name: 'BillingManage',
    component: BillingManage,
  },
  {
  path: '/:catchAll(.*)',
  name: 'NotFound',
  component: () => import('@/components/NotFound.vue')
  }
]
});

router.beforeEach(async (to, from) => {
  const tickerStore=useTickerStore()
  const isAuthenticated = await verifyCfToken();
  if (to.name !== 'Auth' && to.name !== 'RegisterUser' && to.name !== 'BillingSuccess' && to.name !== 'BillingCancel' && !isAuthenticated) {
    if (import.meta.env.VITE_DEV_FLAG==='1'){
    return {path:'login'}
    }
    else{
      window.location.href='https://www.eacsa.us/cdn-cgi/access/logout'
      return false
    }
  }
  if (to.name==='Auth' && isAuthenticated){
    return {path:'/'}
  }
    

    tickerStore.deleteTickers();
    return true;

});


export default router;
