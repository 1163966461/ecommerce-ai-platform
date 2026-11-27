<script setup lang="ts">
import { onMounted, ref } from 'vue';
import {
  Activity,
  BarChart3,
  Bell,
  Brain,
  DollarSign,
  GitCompare,
  Megaphone,
  MessageCircle,
  Package,
  Palette,
  Rocket,
  ShoppingBag,
  Star,
  Target,
  TrendingUp,
  Users,
  Zap,
} from 'lucide-vue-next';
import { cn } from '@/lib/utils';
import type { DashboardDelta, DashboardStats } from '@/lib/types';
import { dashboardService } from '@/lib/services/api';
import StatCard from '@/components/home/StatCard.vue';
import ModuleCard from '@/components/home/ModuleCard.vue';
import DataState from '@/components/common/DataState.vue';

// 首页全部数字与动态均来自 GET /api/dashboard/stats（后端真实聚合）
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
    error.value = err instanceof Error ? err.message : '首页数据加载失败';
  } finally {
    loading.value = false;
  }
};

onMounted(load);

// 环比取值：后端 deltas 按统计项命名，缺失时回退为中性展示
const delta = (key: string): DashboardDelta =>
  stats.value?.deltas?.[key] ?? { change: '0', trend: 'up' };

// 最近动态级别配色（后端 activities[].type）
const activityDot: Record<string, string> = {
  success: 'bg-emerald-400',
  info: 'bg-blue-400',
  warn: 'bg-amber-400',
  error: 'bg-red-400',
};

const activities = () => stats.value?.activities ?? [];
</script>

<template>
  <div class="p-6 lg:p-8">
    <!-- Header -->
    <div class="mb-8">
      <h1 class="text-2xl font-bold text-white">欢迎回来</h1>
      <p class="mt-1 text-sm text-zinc-500">
        快手电商 AI 智能商业平台 — 让 AI 驱动您的电商增长
      </p>
    </div>

    <DataState
      :loading="loading"
      :error="error"
      loading-text="正在加载平台数据…"
    >
      <template v-if="stats">
        <!-- Stats Grid -->
        <div class="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
          <StatCard
            title="总 GMV"
            :value="`¥${(stats.totalGMV / 10000).toFixed(1)}万`"
            :change="delta('totalGMV').change"
            :icon="DollarSign"
            :trend="delta('totalGMV').trend"
          />
          <StatCard
            title="总订单"
            :value="stats.totalOrders.toLocaleString()"
            :change="delta('totalOrders').change"
            :icon="Package"
            :trend="delta('totalOrders').trend"
          />
          <StatCard
            title="活跃投放"
            :value="String(stats.activeCampaigns)"
            :change="delta('activeCampaigns').change"
            :icon="Megaphone"
            :trend="delta('activeCampaigns').trend"
          />
          <StatCard
            title="平均 ROI"
            :value="String(stats.avgROI)"
            :change="delta('avgROI').change"
            :icon="TrendingUp"
            :trend="delta('avgROI').trend"
          />
          <StatCard
            title="今日访客"
            :value="stats.todayVisitors.toLocaleString()"
            :change="delta('todayVisitors').change"
            :icon="Users"
            :trend="delta('todayVisitors').trend"
          />
          <StatCard
            title="转化率"
            :value="`${stats.conversionRate}%`"
            :change="delta('conversionRate').change"
            :icon="Activity"
            :trend="delta('conversionRate').trend"
          />
        </div>

        <!-- Module Cards -->
        <div class="mb-8">
          <h2 class="mb-4 text-lg font-semibold text-white">功能模块</h2>
          <div class="grid grid-cols-1 gap-5 lg:grid-cols-3">
            <ModuleCard
              title="AI 购物助手"
              description="智能对话式选购，让每位用户都拥有专属购物顾问"
              href="/shopping-assistant"
              :icon="ShoppingBag"
              gradient="bg-gradient-to-br from-[#FF4906] to-[#FF7A3D]"
              :features="[
                { icon: MessageCircle, label: '对话选购' },
                { icon: Bell, label: '降价提醒' },
                { icon: Star, label: '评价拆解' },
                { icon: GitCompare, label: '参数比对' },
              ]"
            />
            <ModuleCard
              title="磁力金牛 AI 投放"
              description="四大 Agent 协同，构建智能广告投放决策系统"
              href="/ad-center"
              :icon="Megaphone"
              gradient="bg-gradient-to-br from-[#3B82F6] to-[#60A5FA]"
              :features="[
                { icon: Brain, label: '兴趣推理' },
                { icon: Palette, label: '创意生成' },
                { icon: Package, label: '智能选品' },
                { icon: Target, label: '出价决策' },
              ]"
            />
            <ModuleCard
              title="AI 一键推广"
              description="全流程自动化投放，从选品到上线一键完成"
              href="/auto-promote"
              :icon="Rocket"
              gradient="bg-gradient-to-br from-[#10B981] to-[#34D399]"
              :features="[
                { icon: Zap, label: '智能分析' },
                { icon: Target, label: '精准定位' },
                { icon: Palette, label: '创意自动化' },
                { icon: BarChart3, label: '效果追踪' },
              ]"
            />
          </div>
        </div>

        <!-- Recent Activity -->
        <div class="rounded-xl border border-white/[0.06] bg-[#141420] p-6">
          <div class="mb-4 flex items-center justify-between">
            <h2 class="text-lg font-semibold text-white">最近动态</h2>
            <span class="text-xs text-zinc-600">{{ stats.rangeLabel }}</span>
          </div>

          <div v-if="activities().length === 0" class="py-6 text-center text-sm text-zinc-500">
            暂无运行动态
          </div>

          <div v-else class="space-y-3">
            <div
              v-for="(item, i) in activities()"
              :key="i"
              class="flex items-center gap-4 rounded-lg bg-white/[0.02] px-4 py-3"
            >
              <span class="shrink-0 text-xs text-zinc-600 font-mono">{{ item.time }}</span>
              <div
                :class="
                  cn('h-1.5 w-1.5 shrink-0 rounded-full', activityDot[item.type] || 'bg-blue-400')
                "
              />
              <span class="text-sm text-zinc-400">{{ item.text }}</span>
            </div>
          </div>
        </div>
      </template>
    </DataState>
  </div>
</template>