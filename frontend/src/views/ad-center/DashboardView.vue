<script setup lang="ts">
import { markRaw, onMounted, ref, type Component } from 'vue';
import {
  ArrowDownRight,
  ArrowUpRight,
  BarChart3,
  Calendar,
  DollarSign,
  Eye,
  MousePointerClick,
  TrendingUp,
} from 'lucide-vue-next';
import { cn } from '@/lib/utils';
import type { DashboardStats } from '@/lib/types';
import { dashboardService } from '@/lib/services/api';
import LineChart from '@/components/ad-center/LineChart.vue';
import BarChart from '@/components/ad-center/BarChart.vue';
import DataState from '@/components/common/DataState.vue';

// 看板全部数据来自 GET /api/dashboard/stats（后端由每日投放指标 / 投放计划 / Agent 日志聚合）
const stats = ref<DashboardStats | null>(null);
const loading = ref(true);
const error = ref<string | null>(null);

const load = async () => {
  loading.value = true;
  error.value = null;
  try {
    stats.value = await dashboardService.getStats();
  } catch (err) {
    stats.value = null;
    error.value = err instanceof Error ? err.message : '数据看板加载失败';
  } finally {
    loading.value = false;
  }
};

onMounted(load);

// 指标图标与配色（顺序对应后端 keyMetrics：总曝光 / 点击率 / GMV / ROI）
const metricStyles: { icon: Component; color: string }[] = [
  { icon: markRaw(Eye), color: '#3B82F6' },
  { icon: markRaw(MousePointerClick), color: '#FF4906' },
  { icon: markRaw(DollarSign), color: '#10B981' },
  { icon: markRaw(TrendingUp), color: '#F59E0B' },
];

const funnelColors = ['bg-blue-500', 'bg-[#FF4906]', 'bg-amber-500', 'bg-emerald-500'];

// 指标卡迷你趋势线：仅当后端提供了对应真实序列时才绘制
const seriesFor = (key: string): number[] | null => {
  if (!stats.value) return null;
  if (key === 'gmv') return stats.value.gmvTrend.values;
  if (key === 'ctr') return stats.value.ctrTrend.values;
  return null;
};

const metricStyle = (index: number) =>
  metricStyles[index] ?? { icon: markRaw(TrendingUp), color: '#FF4906' };
</script>

<template>
  <div class="p-6 lg:p-8">
    <!-- Header -->
    <div class="mb-6 flex items-center justify-between">
      <div class="flex items-center gap-3">
        <div
          class="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#10B981] to-[#34D399]"
        >
          <BarChart3 class="h-5 w-5 text-white" />
        </div>
        <div>
          <h1 class="text-xl font-bold text-white">数据看板</h1>
          <p class="text-sm text-zinc-500">投放数据实时监控与分析</p>
        </div>
      </div>
      <div
        class="flex items-center gap-2 rounded-lg border border-white/[0.06] bg-[#141420] px-3 py-2 text-xs text-zinc-400"
      >
        <Calendar class="h-3.5 w-3.5" />
        {{ stats?.rangeLabel || '加载中…' }}
      </div>
    </div>

    <DataState
      :loading="loading"
      :error="error"
      :empty="!stats || stats.keyMetrics.length === 0"
      loading-text="正在加载投放数据…"
      empty-text="暂无投放数据，创建投放计划后即可查看"
    >
      <template v-if="stats">
        <!-- Key Metrics -->
        <div class="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
          <div
            v-for="(m, i) in stats.keyMetrics"
            :key="m.key"
            class="rounded-xl border border-white/[0.06] bg-[#141420] p-4"
          >
            <div class="flex items-center justify-between mb-2">
              <span class="text-xs text-zinc-500">{{ m.label }}</span>
              <component
                :is="metricStyle(i).icon"
                class="h-4 w-4"
                :style="{ color: metricStyle(i).color }"
              />
            </div>
            <p class="text-xl font-bold text-white">{{ m.value }}</p>
            <div class="mt-1 flex items-center gap-1">
              <ArrowUpRight v-if="m.trend === 'up'" class="h-3 w-3 text-emerald-400" />
              <ArrowDownRight v-else class="h-3 w-3 text-red-400" />
              <span :class="cn('text-xs', m.trend === 'up' ? 'text-emerald-400' : 'text-red-400')">
                {{ m.change }}
              </span>
            </div>
            <div v-if="seriesFor(m.key)" class="mt-2">
              <LineChart :data="seriesFor(m.key) || []" :color="metricStyle(i).color" />
            </div>
          </div>
        </div>

        <!-- Charts Row -->
        <div class="mb-6 grid grid-cols-1 gap-5 lg:grid-cols-2">
          <!-- Daily GMV -->
          <div class="rounded-xl border border-white/[0.06] bg-[#141420] p-5">
            <h3 class="mb-4 text-sm font-medium text-white">每日 GMV（万元）</h3>
            <BarChart :data="stats.dailyGMV.values" :labels="stats.dailyGMV.labels" />
          </div>

          <!-- Conversion Funnel -->
          <div class="rounded-xl border border-white/[0.06] bg-[#141420] p-5">
            <h3 class="mb-4 text-sm font-medium text-white">转化漏斗</h3>
            <div class="space-y-3">
              <div
                v-for="(step, i) in stats.funnel"
                :key="step.label"
                class="flex items-center gap-3"
              >
                <span class="w-10 text-xs text-zinc-500">{{ step.label }}</span>
                <div class="flex-1">
                  <div class="h-6 rounded bg-white/[0.04] overflow-hidden">
                    <div
                      :class="
                        cn(
                          'h-full rounded transition-all flex items-center px-2',
                          funnelColors[i] || 'bg-[#FF4906]'
                        )
                      "
                      :style="{ width: Math.max(step.percent, 5) + '%', opacity: 1 - i * 0.15 }"
                    >
                      <span class="text-[10px] text-white font-medium whitespace-nowrap">
                        {{
                          step.value >= 10000
                            ? (step.value / 10000).toFixed(1) + '万'
                            : step.value.toLocaleString()
                        }}
                      </span>
                    </div>
                  </div>
                </div>
                <span class="w-14 text-right text-xs font-mono text-zinc-400">
                  {{ i === 0 ? '100%' : step.percent + '%' }}
                </span>
              </div>
            </div>
          </div>
        </div>

        <!-- Audience Analysis -->
        <div class="rounded-xl border border-white/[0.06] bg-[#141420] p-5">
          <h3 class="mb-4 text-sm font-medium text-white">受众画像</h3>
          <div class="grid grid-cols-1 gap-6 sm:grid-cols-3">
            <!-- Age Distribution -->
            <div>
              <p class="mb-3 text-xs text-zinc-500">年龄分布</p>
              <div class="space-y-2">
                <div
                  v-for="a in stats.audience.age"
                  :key="a.range"
                  class="flex items-center gap-2"
                >
                  <span class="w-12 text-[10px] text-zinc-500">{{ a.range }}</span>
                  <div class="flex-1 h-2 rounded-full bg-white/[0.04]">
                    <div
                      class="h-full rounded-full bg-[#FF4906]"
                      :style="{ width: a.percent + '%' }"
                    />
                  </div>
                  <span class="w-8 text-right text-[10px] text-zinc-400">{{ a.percent }}%</span>
                </div>
              </div>
            </div>

            <!-- Gender -->
            <div>
              <p class="mb-3 text-xs text-zinc-500">性别分布</p>
              <div class="flex items-center gap-4">
                <div class="flex-1">
                  <div class="flex h-3 overflow-hidden rounded-full">
                    <div class="bg-blue-500" :style="{ width: stats.audience.gender.male + '%' }" />
                    <div
                      class="bg-pink-500"
                      :style="{ width: stats.audience.gender.female + '%' }"
                    />
                  </div>
                  <div class="mt-2 flex justify-between text-xs">
                    <span class="text-blue-400">男 {{ stats.audience.gender.male }}%</span>
                    <span class="text-pink-400">女 {{ stats.audience.gender.female }}%</span>
                  </div>
                </div>
              </div>
            </div>

            <!-- Top Interests -->
            <div>
              <p class="mb-3 text-xs text-zinc-500">兴趣标签 TOP5</p>
              <div class="flex flex-wrap gap-1.5">
                <span
                  v-for="(tag, i) in stats.audience.interests"
                  :key="tag"
                  class="rounded-full px-2.5 py-1 text-[10px]"
                  :style="{
                    backgroundColor: `rgba(255, 73, 6, ${0.15 - i * 0.02})`,
                    color: `rgb(${255 - i * 10}, ${100 + i * 20}, ${50 + i * 10})`,
                  }"
                >
                  {{ tag }}
                </span>
              </div>
            </div>
          </div>
        </div>
      </template>
    </DataState>
  </div>
</template>