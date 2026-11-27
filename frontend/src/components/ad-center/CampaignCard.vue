<script setup lang="ts">
import { computed, markRaw, type Component } from 'vue';
import { Activity, DollarSign, Eye, MousePointerClick } from 'lucide-vue-next';
import { cn } from '@/lib/utils';
import type { CampaignPlan } from '@/lib/types';

// 投放计划卡片
const props = defineProps<{ campaign: CampaignPlan }>();

// 计划状态配置
const statusConfig: Record<
  CampaignPlan['status'],
  { label: string; color: string; bg: string }
> = {
  draft: { label: '草稿', color: 'text-zinc-400', bg: 'bg-zinc-400/10' },
  running: { label: '投放中', color: 'text-emerald-400', bg: 'bg-emerald-400/10' },
  paused: { label: '已暂停', color: 'text-yellow-400', bg: 'bg-yellow-400/10' },
  completed: { label: '已完成', color: 'text-blue-400', bg: 'bg-blue-400/10' },
};

const budgetPercent = computed(() =>
  Math.round((props.campaign.spent / props.campaign.budget) * 100)
);

// 核心指标
const metricItems = computed<{ label: string; value: string; icon: Component }[]>(() => [
  {
    label: '曝光',
    value: `${(props.campaign.metrics.impressions / 10000).toFixed(1)}万`,
    icon: markRaw(Eye),
  },
  { label: '点击率', value: `${props.campaign.metrics.ctr}%`, icon: markRaw(MousePointerClick) },
  {
    label: '转化',
    value: props.campaign.metrics.conversions.toLocaleString(),
    icon: markRaw(Activity),
  },
  { label: 'ROI', value: props.campaign.metrics.roi.toFixed(1), icon: markRaw(DollarSign) },
]);
</script>

<template>
  <div
    class="rounded-xl border border-white/[0.06] bg-[#141420] p-5 transition-all hover:border-white/[0.12]"
  >
    <div class="flex items-start justify-between mb-4">
      <div>
        <h3 class="text-sm font-medium text-white">{{ campaign.name }}</h3>
        <p class="mt-0.5 text-xs text-zinc-500">
          {{ campaign.startDate }} ~ {{ campaign.endDate }}
        </p>
      </div>
      <span
        :class="
          cn(
            'rounded-full px-2.5 py-1 text-[10px] font-medium',
            statusConfig[campaign.status].bg,
            statusConfig[campaign.status].color
          )
        "
      >
        {{ statusConfig[campaign.status].label }}
      </span>
    </div>

    <!-- Budget Progress -->
    <div class="mb-4">
      <div class="flex items-center justify-between text-xs mb-1.5">
        <span class="text-zinc-500">预算消耗</span>
        <span class="text-zinc-300">
          ¥{{ campaign.spent.toLocaleString() }} / ¥{{ campaign.budget.toLocaleString() }}
        </span>
      </div>
      <div class="h-1.5 rounded-full bg-white/[0.04]">
        <div
          :class="
            cn(
              'h-full rounded-full transition-all',
              budgetPercent > 90
                ? 'bg-red-500'
                : budgetPercent > 70
                  ? 'bg-yellow-500'
                  : 'bg-[#FF4906]'
            )
          "
          :style="{ width: budgetPercent + '%' }"
        />
      </div>
    </div>

    <!-- Metrics Grid -->
    <div class="grid grid-cols-4 gap-3">
      <div v-for="m in metricItems" :key="m.label" class="text-center">
        <component :is="m.icon" class="mx-auto h-3.5 w-3.5 text-zinc-600 mb-1" />
        <p class="text-sm font-bold text-white">{{ m.value }}</p>
        <p class="text-[10px] text-zinc-600">{{ m.label }}</p>
      </div>
    </div>
  </div>
</template>