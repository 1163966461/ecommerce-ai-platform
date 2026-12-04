<script setup lang="ts">
import { computed, markRaw, onMounted, ref } from 'vue';
import { AlertCircle, Bell, CheckCircle2, Clock, Plus } from 'lucide-vue-next';
import { cn } from '@/lib/utils';
import type { PriceAlert, Product } from '@/lib/types';
import { priceAlertService, productService } from '@/lib/services/api';
import DataState from '@/components/common/DataState.vue';
import PriceChart from '@/components/shopping-assistant/PriceChart.vue';
import AddAlertModal from '@/components/shopping-assistant/AddAlertModal.vue';

const alerts = ref<PriceAlert[]>([]);
const products = ref<Product[]>([]);
const showModal = ref(false);

// 加载中 / 接口错误 / 创建失败 三态；接口不可用时只提示，不伪造数据
const loading = ref(true);
const error = ref<string | null>(null);
const createError = ref<string | null>(null);

const load = async () => {
  loading.value = true;
  error.value = null;
  try {
    const [alertList, productList] = await Promise.all([
      priceAlertService.getAlerts(),
      productService.getProducts(),
    ]);
    alerts.value = alertList;
    products.value = productList;
  } catch (err) {
    alerts.value = [];
    products.value = [];
    error.value = err instanceof Error ? err.message : '加载降价提醒数据失败';
  } finally {
    loading.value = false;
  }
};

onMounted(load);

const handleAdd = async (productId: string, targetPrice: number) => {
  createError.value = null;
  try {
    // 调用后端创建降价提醒（数据真实入库）
    const newAlert = await priceAlertService.createAlert(productId, targetPrice);
    alerts.value = [newAlert, ...alerts.value];
  } catch (err) {
    createError.value = err instanceof Error ? err.message : '创建降价提醒失败';
  }
};

const statusConfig = {
  active: { label: '监控中', icon: markRaw(Clock), color: 'text-blue-400', bg: 'bg-blue-400/10' },
  triggered: {
    label: '已触发',
    icon: markRaw(CheckCircle2),
    color: 'text-emerald-400',
    bg: 'bg-emerald-400/10',
  },
  expired: {
    label: '已过期',
    icon: markRaw(AlertCircle),
    color: 'text-zinc-500',
    bg: 'bg-zinc-500/10',
  },
};

// 顶部统计（全部由后端返回的真实提醒列表推导）
const stats = computed(() => [
  {
    label: '监控中',
    value: alerts.value.filter((a) => a.status === 'active').length,
    color: 'text-blue-400',
  },
  {
    label: '已触发',
    value: alerts.value.filter((a) => a.status === 'triggered').length,
    color: 'text-emerald-400',
  },
  { label: '总提醒', value: alerts.value.length, color: 'text-zinc-300' },
]);

// 相对历史首价计算降幅
const alertDiscount = (alert: PriceAlert) =>
  Math.round((1 - alert.currentPrice / (alert.historyPrices[0]?.price || alert.currentPrice)) * 100);
</script>

<template>
  <div class="p-6 lg:p-8">
    <!-- Header -->
    <div class="mb-6 flex items-center justify-between">
      <div class="flex items-center gap-3">
        <div
          class="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#F59E0B] to-[#FBBF24]"
        >
          <Bell class="h-5 w-5 text-white" />
        </div>
        <div>
          <h1 class="text-xl font-bold text-white">降价提醒</h1>
          <p class="text-sm text-zinc-500">设置目标价，降价第一时间通知您</p>
        </div>
      </div>
      <button
        class="flex items-center gap-2 rounded-lg bg-[#4F46E5] px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-[#4338CA]"
        @click="showModal = true"
      >
        <Plus class="h-4 w-4" />
        新建提醒
      </button>
    </div>

    <!-- 创建失败提示（后端返回的错误信息） -->
    <div
      v-if="createError"
      class="mb-4 flex items-start gap-2 rounded-xl border border-red-500/25 bg-red-500/5 p-3 text-xs text-red-400"
    >
      <AlertCircle class="mt-0.5 h-4 w-4 shrink-0" />
      <span class="flex-1">创建提醒失败：{{ createError }}</span>
      <button class="shrink-0 text-zinc-500 hover:text-zinc-300" @click="createError = null">
        关闭
      </button>
    </div>

    <DataState
      :loading="loading"
      :error="error"
      :empty="alerts.length === 0"
      loading-text="正在加载降价提醒数据…"
      empty-text="暂无降价提醒，点击右上角「新建提醒」添加"
    >
      <!-- Stats -->
      <div class="mb-6 grid grid-cols-3 gap-4">
        <div
          v-for="s in stats"
          :key="s.label"
          class="rounded-xl border border-white/[0.06] bg-[#141420] p-4"
        >
          <p class="text-xs text-zinc-500">{{ s.label }}</p>
          <p :class="cn('mt-1 text-2xl font-bold', s.color)">{{ s.value }}</p>
        </div>
      </div>

      <!-- Alert List -->
      <div class="space-y-4">
        <div
          v-for="alert in alerts"
          :key="alert.id"
          class="rounded-xl border border-white/[0.06] bg-[#141420] p-5 transition-all hover:border-white/[0.1]"
        >
          <div class="flex gap-4">
            <img
              :src="alert.productImage"
              :alt="alert.productName"
              class="h-20 w-20 shrink-0 rounded-xl object-cover"
            />
            <div class="flex-1 min-w-0">
              <div class="flex items-start justify-between">
                <div>
                  <h3 class="text-sm font-medium text-white">{{ alert.productName }}</h3>
                  <div class="mt-2 flex items-center gap-3">
                    <span class="text-lg font-bold text-[#4F46E5]">¥{{ alert.currentPrice }}</span>
                    <span class="text-xs text-zinc-600 line-through">
                      ¥{{ alert.historyPrices[0]?.price || alert.currentPrice }}
                    </span>
                    <span
                      class="rounded bg-emerald-500/10 px-1.5 py-0.5 text-[10px] text-emerald-400"
                    >
                      降{{ alertDiscount(alert) }}%
                    </span>
                  </div>
                </div>
                <div
                  :class="
                    cn(
                      'flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs',
                      statusConfig[alert.status].bg,
                      statusConfig[alert.status].color
                    )
                  "
                >
                  <component :is="statusConfig[alert.status].icon" class="h-3 w-3" />
                  {{ statusConfig[alert.status].label }}
                </div>
              </div>

              <div class="mt-3 flex items-end justify-between">
                <div class="flex-1">
                  <PriceChart :data="alert.historyPrices" :current-price="alert.currentPrice" />
                </div>
                <div class="ml-4 text-right">
                  <p class="text-[10px] text-zinc-600">目标价</p>
                  <p class="text-sm font-medium text-zinc-300">¥{{ alert.targetPrice }}</p>
                  <p class="mt-1 text-[10px] text-zinc-600">
                    <span v-if="alert.currentPrice <= alert.targetPrice" class="text-emerald-400"
                      >已达目标价!</span
                    >
                    <template v-else>还差 ¥{{ alert.currentPrice - alert.targetPrice }}</template>
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </DataState>

    <AddAlertModal
      v-if="showModal"
      :products="products"
      @close="showModal = false"
      @add="handleAdd"
    />
  </div>
</template>