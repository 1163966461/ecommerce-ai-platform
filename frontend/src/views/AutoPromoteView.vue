<script setup lang="ts">
import { computed, markRaw, onMounted, ref, type Component } from 'vue';
import {
  AlertCircle,
  Brain,
  CheckCircle2,
  DollarSign,
  Loader2,
  Package,
  Palette,
  Rocket,
  Zap,
} from 'lucide-vue-next';
import { cn } from '@/lib/utils';
import type { Product, PromoteStep, PromoteTask } from '@/lib/types';
import { productService, promoteService } from '@/lib/services/api';
import DataState from '@/components/common/DataState.vue';

// 步骤图标
const stepIcons: Record<number, Component> = {
  1: markRaw(Package),
  2: markRaw(Brain),
  3: markRaw(Palette),
  4: markRaw(DollarSign),
  5: markRaw(Rocket),
};

// 步骤状态配置
const stepStatusConfig: Record<
  PromoteStep['status'],
  { label: string; color: string; bg: string; border: string }
> = {
  pending: { label: '等待中', color: 'text-zinc-500', bg: 'bg-zinc-500/10', border: 'border-zinc-700' },
  running: { label: '执行中', color: 'text-blue-400', bg: 'bg-blue-400/10', border: 'border-blue-500/40' },
  completed: {
    label: '已完成',
    color: 'text-emerald-400',
    bg: 'bg-emerald-400/10',
    border: 'border-emerald-500/40',
  },
  failed: { label: '失败', color: 'text-red-400', bg: 'bg-red-400/10', border: 'border-red-500/40' },
  skipped: { label: '已跳过', color: 'text-zinc-600', bg: 'bg-zinc-600/10', border: 'border-zinc-700' },
};

// 快捷预算
const budgetPresets = ['2000', '5000', '10000', '20000'];

const products = ref<Product[]>([]);
const selectedProduct = ref('');
const budget = ref('5000');
const task = ref<PromoteTask | null>(null);
const isRunning = ref(false);

// 商品列表三态
const loading = ref(true);
const loadError = ref<string | null>(null);

// 创建任务失败提示
const startError = ref<string | null>(null);

const loadProducts = async () => {
  loading.value = true;
  loadError.value = null;
  try {
    const list = await productService.getProducts();
    products.value = list;
    selectedProduct.value = list[0]?.id || '';
  } catch (err) {
    products.value = [];
    loadError.value = err instanceof Error ? err.message : '商品列表加载失败';
  } finally {
    loading.value = false;
  }
};

onMounted(loadProducts);

// 预算输入
const handleBudgetInput = (event: Event) => {
  budget.value = (event.target as HTMLInputElement).value;
};

// 一键启动推广：后端同步跑完 5 个步骤并返回真实结论与投放计划
const handleStart = async () => {
  if (!selectedProduct.value) return;
  isRunning.value = true;
  startError.value = null;
  task.value = null;

  try {
    task.value = await promoteService.createTask(selectedProduct.value, Number(budget.value));
  } catch (err) {
    task.value = null;
    startError.value = err instanceof Error ? err.message : '创建推广任务失败';
  } finally {
    isRunning.value = false;
  }
};

// 后端返回的投放计划（来自 task.result，全部为真实计算值）
const plan = computed(() => task.value?.result);

// 步骤耗时格式化：后端返回毫秒。纯本地计算步骤常不足 1ms，此时保留两位小数，避免显示为 "0ms"
const durationLabel = (ms: number) => {
  if (!Number.isFinite(ms) || ms <= 0) return '<1ms';
  if (ms < 10) return `${ms.toFixed(2)}ms`;
  if (ms < 1000) return `${Math.round(ms)}ms`;
  return `${(ms / 1000).toFixed(1)}s`;
};

const planSummary = computed(() => {
  const p = plan.value;
  if (!p) return '';
  return `预算 ¥${p.budget.toLocaleString()} · 预估触达 ${p.targetAudience.estimatedReach.toLocaleString()} 人 · 预估 ROI ${p.metrics.roi.toFixed(2)}`;
});
</script>

<template>
  <div class="p-6 lg:p-8">
    <!-- Header -->
    <div class="mb-8 flex items-center gap-3">
      <div
        class="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#10B981] to-[#34D399]"
      >
        <Rocket class="h-5 w-5 text-white" />
      </div>
      <div>
        <h1 class="text-xl font-bold text-white">AI 一键推广</h1>
        <p class="text-sm text-zinc-500">全流程自动化投放，从选品到上线一键完成</p>
      </div>
    </div>

    <DataState :loading="loading" :error="loadError" loading-text="正在加载商品列表…">
      <div class="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <!-- Left: Configuration -->
        <div class="lg:col-span-2 space-y-5">
          <!-- Product Selection -->
          <div class="rounded-xl border border-white/[0.06] bg-[#141420] p-5">
            <h3 class="mb-4 text-sm font-medium text-white">选择推广商品</h3>
            <div v-if="products.length === 0" class="py-6 text-center text-xs text-zinc-500">
              暂无可推广商品
            </div>
            <div v-else class="space-y-2">
              <button
                v-for="p in products"
                :key="p.id"
                type="button"
                :class="
                  cn(
                    'flex w-full items-center gap-3 rounded-lg border p-3 text-left transition-all',
                    selectedProduct === p.id
                      ? 'border-[#4F46E5]/30 bg-[#4F46E5]/5'
                      : 'border-white/[0.04] hover:border-white/[0.08]'
                  )
                "
                @click="selectedProduct = p.id"
              >
                <img :src="p.image" alt="" class="h-10 w-10 rounded-lg object-cover" />
                <div class="flex-1 min-w-0">
                  <p class="text-xs font-medium text-white truncate">{{ p.name }}</p>
                  <p class="text-[10px] text-zinc-500">
                    {{ p.category }} | 月销 {{ (p.salesCount / 10000).toFixed(1) }}万
                  </p>
                </div>
                <span class="text-xs font-bold text-[#4F46E5]">¥{{ p.price }}</span>
              </button>
            </div>
          </div>

          <!-- Budget -->
          <div class="rounded-xl border border-white/[0.06] bg-[#141420] p-5">
            <h3 class="mb-4 text-sm font-medium text-white">预算设置</h3>
            <div class="space-y-3">
              <div>
                <label class="mb-1.5 block text-xs text-zinc-500">总预算（元）</label>
                <input
                  type="number"
                  :value="budget"
                  class="w-full rounded-lg border border-white/[0.08] bg-[#1E1E2E] px-3 py-2.5 text-sm text-white focus:border-[#4F46E5]/50 focus:outline-none"
                  @input="handleBudgetInput"
                />
              </div>
              <div class="flex gap-2">
                <button
                  v-for="v in budgetPresets"
                  :key="v"
                  type="button"
                  :class="
                    cn(
                      'flex-1 rounded-lg border py-2 text-xs transition-all',
                      budget === v
                        ? 'border-[#4F46E5]/30 bg-[#4F46E5]/10 text-[#4F46E5]'
                        : 'border-white/[0.06] text-zinc-500 hover:border-white/[0.12]'
                    )
                  "
                  @click="budget = v"
                >
                  ¥{{ Number(v).toLocaleString() }}
                </button>
              </div>
            </div>
          </div>

          <!-- Start Button -->
          <button
            type="button"
            :disabled="isRunning || !selectedProduct"
            :class="
              cn(
                'flex w-full items-center justify-center gap-2 rounded-xl py-4 text-sm font-semibold transition-all',
                isRunning || !selectedProduct
                  ? 'bg-zinc-800 text-zinc-500 cursor-not-allowed'
                  : 'bg-gradient-to-r from-[#4F46E5] to-[#7C3AED] text-white hover:shadow-[0_4px_24px_rgba(79,70,229,0.3)]'
              )
            "
            @click="handleStart"
          >
            <template v-if="isRunning">
              <Loader2 class="h-4 w-4 animate-spin" /> 正在执行...
            </template>
            <template v-else>
              <Rocket class="h-4 w-4" /> 一键启动 AI 推广
            </template>
          </button>

          <p
            v-if="startError"
            class="flex items-start gap-2 rounded-lg border border-red-500/25 bg-red-500/5 px-3 py-2.5 text-xs text-red-400"
          >
            <AlertCircle class="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span>{{ startError }}</span>
          </p>
        </div>

        <!-- Right: Execution Flow -->
        <div class="lg:col-span-3">
          <div class="rounded-xl border border-white/[0.06] bg-[#141420] p-5">
            <div class="flex items-center justify-between mb-5">
              <h3 class="text-sm font-medium text-white">执行流程</h3>
              <span
                v-if="task"
                :class="
                  cn(
                    'rounded-full px-2.5 py-1 text-[10px] font-medium',
                    task.status === 'completed'
                      ? 'bg-emerald-400/10 text-emerald-400'
                      : task.status === 'failed'
                        ? 'bg-red-400/10 text-red-400'
                        : 'bg-blue-400/10 text-blue-400'
                  )
                "
              >
                {{
                  task.status === 'completed'
                    ? '已完成'
                    : task.status === 'failed'
                      ? '失败'
                      : task.status === 'analyzing'
                        ? '分析中'
                        : task.status === 'planning'
                          ? '规划中'
                          : task.status === 'executing'
                            ? '执行中'
                            : '等待'
                }}
              </span>
            </div>

            <div v-if="!task" class="flex flex-col items-center justify-center py-16">
              <div
                class="flex h-16 w-16 items-center justify-center rounded-2xl bg-white/[0.02] mb-4"
              >
                <Rocket class="h-8 w-8 text-zinc-700" />
              </div>
              <p class="text-sm text-zinc-500">配置参数后点击「一键启动」</p>
              <p class="mt-1 text-xs text-zinc-600">AI 将自动完成分析、创意、出价、投放全流程</p>
            </div>

            <div v-else class="space-y-3">
              <div v-for="(step, i) in task.steps" :key="step.id" class="relative">
                <!-- Connector Line -->
                <div
                  v-if="i !== task.steps.length - 1"
                  :class="
                    cn(
                      'absolute left-5 top-12 h-[calc(100%-8px)] w-px',
                      step.status === 'completed' ? 'bg-emerald-500/30' : 'bg-white/[0.04]'
                    )
                  "
                />

                <div
                  :class="
                    cn(
                      'relative flex items-start gap-4 rounded-xl border p-4 transition-all',
                      stepStatusConfig[step.status].border,
                      step.status === 'running' && 'animate-pulse'
                    )
                  "
                >
                  <!-- Step Icon -->
                  <div
                    :class="
                      cn(
                        'flex h-10 w-10 shrink-0 items-center justify-center rounded-xl',
                        stepStatusConfig[step.status].bg
                      )
                    "
                  >
                    <Loader2
                      v-if="step.status === 'running'"
                      :class="cn('h-5 w-5 animate-spin', stepStatusConfig[step.status].color)"
                    />
                    <CheckCircle2
                      v-else-if="step.status === 'completed'"
                      :class="cn('h-5 w-5', stepStatusConfig[step.status].color)"
                    />
                    <component
                      v-else
                      :is="stepIcons[step.id] || Zap"
                      :class="cn('h-5 w-5', stepStatusConfig[step.status].color)"
                    />
                  </div>

                  <div class="flex-1 min-w-0">
                    <div class="flex items-center justify-between">
                      <h4 class="text-sm font-medium text-white">{{ step.name }}</h4>
                      <div class="flex items-center gap-2">
                        <span v-if="step.duration" class="text-[10px] text-zinc-600">
                          {{ durationLabel(step.duration) }}
                        </span>
                        <span
                          :class="
                            cn(
                              'rounded-full px-2 py-0.5 text-[10px]',
                              stepStatusConfig[step.status].bg,
                              stepStatusConfig[step.status].color
                            )
                          "
                        >
                          {{ stepStatusConfig[step.status].label }}
                        </span>
                      </div>
                    </div>
                    <p class="mt-0.5 text-xs text-zinc-500">{{ step.description }}</p>
                    <p
                      v-if="step.result"
                      class="mt-2 rounded-lg bg-white/[0.02] px-3 py-2 text-xs text-zinc-300"
                    >
                      {{ step.result }}
                    </p>
                  </div>
                </div>
              </div>

              <!-- Completion Summary（后端返回的真实投放计划） -->
              <div
                v-if="task.status === 'completed' && plan"
                class="mt-4 rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4"
              >
                <div class="flex items-start gap-3">
                  <CheckCircle2 class="mt-0.5 h-5 w-5 shrink-0 text-emerald-400" />
                  <div class="flex-1 min-w-0">
                    <p class="text-sm font-medium text-emerald-400">推广任务已完成</p>
                    <p class="mt-0.5 text-xs text-zinc-400">{{ planSummary }}</p>

                    <div class="mt-3 grid grid-cols-2 gap-2 text-[11px] sm:grid-cols-4">
                      <div class="rounded-lg bg-white/[0.03] px-3 py-2">
                        <p class="text-zinc-500">预估曝光</p>
                        <p class="mt-0.5 font-medium text-white">
                          {{ plan.metrics.impressions.toLocaleString() }}
                        </p>
                      </div>
                      <div class="rounded-lg bg-white/[0.03] px-3 py-2">
                        <p class="text-zinc-500">预估点击</p>
                        <p class="mt-0.5 font-medium text-white">
                          {{ plan.metrics.clicks.toLocaleString() }}
                        </p>
                      </div>
                      <div class="rounded-lg bg-white/[0.03] px-3 py-2">
                        <p class="text-zinc-500">预估转化</p>
                        <p class="mt-0.5 font-medium text-white">
                          {{ plan.metrics.conversions.toLocaleString() }}
                        </p>
                      </div>
                      <div class="rounded-lg bg-white/[0.03] px-3 py-2">
                        <p class="text-zinc-500">预估 ROI</p>
                        <p class="mt-0.5 font-medium text-white">
                          {{ plan.metrics.roi.toFixed(2) }}
                        </p>
                      </div>
                    </div>

                    <p class="mt-3 text-[11px] text-zinc-500">
                      目标人群 {{ plan.targetAudience.ageRange[0] }}-{{
                        plan.targetAudience.ageRange[1]
                      }} 岁 · {{ plan.targetAudience.regions.join('、') }} · 兴趣
                      {{ plan.targetAudience.interests.slice(0, 4).join('、') }}
                    </p>
                    <p class="mt-1 text-[11px] text-zinc-500">
                      四个 Agent 已完成决策（{{ plan.agentResults.length }} 项结果）· 计划周期
                      {{ plan.startDate }} ~ {{ plan.endDate }}
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </DataState>
  </div>
</template>