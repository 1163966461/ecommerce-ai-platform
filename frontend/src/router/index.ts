import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router';

const APP_TITLE = '快手电商AI';

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'home',
    component: () => import('@/views/HomeView.vue'),
    meta: { title: '首页' },
  },
  {
    path: '/shopping-assistant',
    name: 'shopping-assistant',
    component: () => import('@/views/shopping-assistant/ChatView.vue'),
    meta: { title: '智能对话' },
  },
  {
    path: '/shopping-assistant/price-alert',
    name: 'price-alert',
    component: () => import('@/views/shopping-assistant/PriceAlertView.vue'),
    meta: { title: '降价提醒' },
  },
  {
    path: '/shopping-assistant/review-analysis',
    name: 'review-analysis',
    component: () => import('@/views/shopping-assistant/ReviewAnalysisView.vue'),
    meta: { title: '评价拆解' },
  },
  {
    path: '/shopping-assistant/compare',
    name: 'compare',
    component: () => import('@/views/shopping-assistant/CompareView.vue'),
    meta: { title: '参数比对' },
  },
  {
    path: '/ad-center',
    name: 'ad-center',
    component: () => import('@/views/ad-center/AdCenterView.vue'),
    meta: { title: '投放中枢' },
  },
  {
    path: '/ad-center/agents',
    name: 'ad-center-agents',
    component: () => import('@/views/ad-center/AgentsView.vue'),
    meta: { title: 'Agent 管理' },
  },
  {
    path: '/ad-center/dashboard',
    name: 'ad-center-dashboard',
    component: () => import('@/views/ad-center/DashboardView.vue'),
    meta: { title: '数据看板' },
  },
  {
    path: '/auto-promote',
    name: 'auto-promote',
    component: () => import('@/views/AutoPromoteView.vue'),
    meta: { title: '一键推广' },
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/',
  },
];

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
});

router.afterEach((to) => {
  const title = to.meta.title as string | undefined;
  document.title = title ? `${title} | ${APP_TITLE}` : APP_TITLE;
});

export default router;