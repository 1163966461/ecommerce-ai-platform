<script setup lang="ts">
import { computed, markRaw, onMounted, ref, type Component } from 'vue';
import {
  Activity,
  AlertCircle,
  ArrowDownRight,
  ArrowUpRight,
  Brain,
  CheckCircle2,
  ChevronRight,
  Clock,
  Cpu,
  Layers,
  Link2,
  Loader2,
  Package,
  Palette,
  Pause,
  Play,
  PlayCircle,
  RefreshCw,
  TrendingUp,
  Workflow,
  Zap,
} from 'lucide-vue-next';
import { cn } from '@/lib/utils';
import type {
  Agent,
  AgentKey,
  AgentLog,
  AgentType,
  OrchestrationGraph,
  OrchestrationResult,
} from '@/lib/types';
import { agentService } from '@/lib/services/api';

// Agent 类型配置
const agentConfig: Record<AgentType, { icon: Component; color: string; gradient: string }> = {
  interest: { icon: markRaw(Brain), color: 'text-purple-400', gradient: 'from-purple-500 to-purple-600' },
  creative: { icon: markRaw(Palette), color: 'text-pink-400', gradient: 'from-pink-500 to-pink-600' },
  product: { icon: markRaw(Package), color: 'text-amber-400', gradient: 'from-amber-500 to-amber-600' },
  bidding: { icon: markRaw(TrendingUp), color: 'text-cyan-400', gradient: 'from-cyan-500 to-cyan-600' },
};

// Agent 状态配置
const statusConfig: Record<
  Agent['status'],
  { label: string; icon: Component; color: string; bg: string }
> = {
  idle: { label: '待命', icon: markRaw(Clock), color: 'text-zinc-400', bg: 'bg-zinc-400/10' },
  running: { label: '运行中', icon: markRaw(Activity), color: 'text-blue-400', bg: 'bg-blue-400/10' },
  completed: {
    label: '已完成',
    icon: markRaw(CheckCircle2),
    color: 'text-emerald-400',
    bg: 'bg-emerald-400/10',
  },
  error: { label: '异常', icon: markRaw(AlertCircle), color: 'text-red-400', bg: 'bg-red-400/10' },
};

// 日志级别配色
const logLevelColors: Record<AgentLog['level'], string> = {
  info: 'text-blue-400',
  warn: 'text-yellow-400',
  error: 'text-red-400',
  success: 'text-emerald-400',
};

const agents = ref<Agent[]>([]);
const selectedAgent = ref<string | null>(null);

// Agent 列表三态
const agentsLoading = ref(true);
const agentsError = ref<string | null>(null);

// LangGraph 编排：图拓扑 + 最近一次执行结果
const graph = ref<OrchestrationGraph | null>(null);
const graphLoading = ref(true);
const graphError = ref<string | null>(null);
const runtime = ref<OrchestrationResult | null>(null);
const running = ref(false);
const runError = ref<string | null>(null);

// GET /api/agents：失败时展示错误提示，不使用本地兜底数据
const loadAgents = async () => {
  agentsLoading.value = true;
  agentsError.value = null;
  try {
    agents.value = await agentService.getAgents();
  } catch (err) {
    agents.value = [];
    agentsError.value = err instanceof Error ? err.message : 'Agent 列表加载失败';
  } finally {
    agentsLoading.value = false;
  }
};

// GET /api/agents/graph：失败时展示错误提示，不再降级为静态拓扑
const loadGraph = async () => {
  graphLoading.value = true;
  graphError.value = null;
  try {
    graph.value = await agentService.getGraph();
  } catch (err) {
    graph.value = null;
    graphError.value = err instanceof Error ? err.message : '编排拓扑加载失败';
  } finally {
    graphLoading.value = false;
  }
};

onMounted(() => {
  loadAgents();
  loadGraph();
});

// 当前选中的 Agent
const selected = computed(() => agents.value.find((a) => a.id === selectedAgent.value));

/* ============================================================
 * LangGraph 编排拓扑（GET /api/agents/graph）
 * 全部字段来自后端真实响应；接口失败时展示错误提示，不伪造拓扑
 * ============================================================ */

// 引擎是否真实可用（后端返回 LangGraph 拓扑）
const graphLive = computed(
  () => !!graph.value && graph.value.engineAvailable && graph.value.engine !== 'unavailable'
);

const graphNodes = computed(() => graph.value?.nodes ?? []);
const agentNodes = computed(() => graphNodes.value.filter((n) => n.kind === 'agent'));
const supervisorNode = computed(() => graphNodes.value.find((n) => n.kind === 'supervisor'));
const dispatchEdges = computed(() =>
  (graph.value?.edges ?? []).filter((e) => e.kind === 'conditional')
);
const loopEdges = computed(() => (graph.value?.edges ?? []).filter((e) => e.kind === 'loop'));

// 三大可选模块（prompt / skill / MCP）启用状态
const CAPABILITY_META: {
  key: 'prompts' | 'skills' | 'mcp';
  label: string;
  hint: string;
  icon: Component;
}[] = [
  { key: 'prompts', label: 'Prompt 模块', hint: '版本化提示词注册表', icon: markRaw(Layers) },
  { key: 'skills', label: 'Skill 模块', hint: '可复用能力技能', icon: markRaw(Zap) },
  { key: 'mcp', label: 'MCP 模块', hint: '工具协议与工具节点', icon: markRaw(Link2) },
];

const capabilityList = computed(() =>
  CAPABILITY_META.map((meta) => ({
    ...meta,
    enabled: graph.value?.capabilities[meta.key] ?? false,
  }))
);

// 执行模式（full / audience / creative / selection / bidding）
const MODE_LABELS: Record<string, string> = {
  full: '全链路',
  audience: '受众分析',
  creative: '创意生成',
  selection: '选品排序',
  bidding: '出价决策',
};

const modeChips = computed(() =>
  Object.entries(graph.value?.modes ?? {}).map(([mode, keys]) => ({
    mode,
    label: MODE_LABELS[mode] ?? mode,
    keys,
    active: mode === graph.value?.defaultMode,
  }))
);

// 当前选中 Agent 对应的编排节点
const selectedNode = computed(() => {
  const type = selected.value?.type;
  if (!type) return undefined;
  return agentNodes.value.find((n) => n.type === type);
});

// 取某个节点最近一次执行产出
const runtimeOf = (key?: AgentKey) => {
  if (!key || !runtime.value) return undefined;
  return runtime.value.agents.find((a) => a.agent === key);
};

// 时间线事件中文标签
const EVENT_LABELS: Record<string, string> = {
  plan: '生成计划',
  dispatch: '派发节点',
  'agent.end': '节点完成',
  reoptimize: '优化回路',
  'run.end': '编排结束',
  'run.guard': '护栏中止',
};

const labelOf = (type: string) => EVENT_LABELS[type] ?? type;

// 触发一次完整编排：成功后用真实产出覆盖节点指标
async function executeGraph() {
  running.value = true;
  runError.value = null;
  try {
    const result = await agentService.runOrchestration({
      productId: 'p001',
      budget: 5000,
      goal: 'conversion',
      mode: 'full',
    });
    if (result) {
      runtime.value = result;
    } else {
      runError.value = '编排接口不可用：请确认后端已启动（默认 http://localhost:8000）';
    }
  } catch (err) {
    runError.value = err instanceof Error ? err.message : '编排执行失败';
  } finally {
    running.value = false;
  }
}
</script>

<template>
  <div class="p-6 lg:p-8">
    <!-- Header -->
    <div class="mb-6 flex items-center gap-3">
      <div
        class="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#8B5CF6] to-[#A78BFA]"
      >
        <Brain class="h-5 w-5 text-white" />
      </div>
      <div>
        <h1 class="text-xl font-bold text-white">Agent 管理</h1>
        <p class="text-sm text-zinc-500">管理四大智能 Agent，监控运行状态</p>
      </div>
    </div>

    <!-- LangGraph 编排拓扑 -->
    <div class="mb-6 rounded-xl border border-white/[0.06] bg-[#141420] p-5">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div class="flex items-center gap-3">
          <div
            class="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#4F46E5] to-[#7C3AED]"
          >
            <Workflow class="h-5 w-5 text-white" />
          </div>
          <div>
            <h2 class="text-base font-semibold text-white">LangGraph 编排拓扑</h2>
            <p class="text-xs text-zinc-500">
              <template v-if="graph">
                {{ graph.pattern }} 模式 · 入口 {{ graph.entry }} → 出口 {{ graph.end }} · 最多
                {{ graph.maxSteps }} 步
              </template>
              <template v-else>等待后端返回编排拓扑…</template>
            </p>
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <span
            :class="
              cn(
                'flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium',
                graphLive ? 'bg-emerald-400/10 text-emerald-400' : 'bg-amber-400/10 text-amber-400'
              )
            "
          >
            <Cpu class="h-3.5 w-3.5" />
            {{ graphLive ? `LangGraph v${graph?.engineVersion || '-'}` : '后端未连接' }}
          </span>
          <span
            v-for="cap in capabilityList"
            :key="cap.key"
            :title="cap.hint"
            :class="
              cn(
                'flex items-center gap-1.5 rounded-full px-3 py-1 text-xs',
                cap.enabled ? 'bg-white/[0.06] text-zinc-200' : 'bg-white/[0.02] text-zinc-500'
              )
            "
          >
            <component :is="cap.icon" class="h-3.5 w-3.5" />
            {{ cap.label }}
          </span>
        </div>
      </div>

      <p
        v-if="graphError"
        class="mt-3 flex items-start gap-2 rounded-lg bg-red-400/5 px-3 py-2 text-xs text-red-400"
      >
        <AlertCircle class="mt-0.5 h-3.5 w-3.5 shrink-0" />
        <span>{{ graphError }}（请确认后端服务已启动，默认 http://localhost:8000）</span>
      </p>

      <div
        v-else-if="graphLoading"
        class="mt-4 flex items-center gap-2 py-6 text-xs text-zinc-500"
      >
        <Loader2 class="h-4 w-4 animate-spin text-[#4F46E5]" />
        正在加载后端编排拓扑…
      </div>

      <!-- 以下拓扑内容全部来自 GET /api/agents/graph -->
      <template v-else-if="graph">
      <p
        v-if="!graphLive && graph.engineError"
        class="mt-3 rounded-lg bg-amber-400/5 px-3 py-2 text-xs text-amber-400/80"
      >
        {{ graph.engineError }}
      </p>

      <!-- 执行链路：__start__ → supervisor → __end__ -->
      <div class="mt-4 flex flex-wrap items-center gap-2 text-xs">
        <span class="rounded-md bg-white/[0.04] px-2.5 py-1 font-mono text-zinc-400">__start__</span>
        <ChevronRight class="h-3.5 w-3.5 text-zinc-600" />
        <span class="rounded-md bg-[#4F46E5]/10 px-2.5 py-1 font-mono text-[#7C3AED]">
          {{ supervisorNode?.node || 'supervisor' }}
        </span>
        <ChevronRight class="h-3.5 w-3.5 text-zinc-600" />
        <span class="rounded-md bg-white/[0.04] px-2.5 py-1 font-mono text-zinc-400">
          {{ graph?.end || '__end__' }}
        </span>
        <span v-if="supervisorNode?.description" class="ml-1 truncate text-zinc-500">
          {{ supervisorNode.description }}
        </span>
      </div>

      <!-- 四个 Agent 节点（supervisor 条件派发 + 回环） -->
      <div class="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <div
          v-for="node in agentNodes"
          :key="node.node"
          class="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3.5"
        >
          <div class="flex items-center justify-between gap-2">
            <span class="flex min-w-0 items-center gap-1.5 text-xs font-medium text-white">
              <span
                class="flex h-5 w-5 shrink-0 items-center justify-center rounded-md bg-white/[0.06] text-[10px] text-zinc-300"
              >
                {{ node.order }}
              </span>
              <span class="truncate">{{ node.name }}</span>
            </span>
            <span
              v-if="runtimeOf(node.key)"
              class="shrink-0 rounded-md bg-emerald-400/10 px-1.5 py-0.5 text-[10px] text-emerald-400"
            >
              {{ runtimeOf(node.key)?.latencyMs }}ms
            </span>
          </div>
          <p class="mt-2 truncate font-mono text-[10px] text-zinc-500">
            {{ node.node }} · {{ node.agent_id }}
          </p>
          <p class="mt-1.5 text-[11px] leading-relaxed text-zinc-400">{{ node.description }}</p>
          <dl class="mt-2.5 space-y-1 text-[10px] text-zinc-500">
            <div class="flex gap-1.5">
              <dt class="shrink-0 text-zinc-600">skill</dt>
              <dd class="truncate font-mono text-zinc-400">{{ node.skill }}</dd>
            </div>
            <div class="flex gap-1.5">
              <dt class="shrink-0 text-zinc-600">prompt</dt>
              <dd class="truncate font-mono text-zinc-400">{{ node.prompt }}</dd>
            </div>
            <div class="flex gap-1.5">
              <dt class="shrink-0 text-zinc-600">tools</dt>
              <dd class="truncate font-mono text-zinc-400">{{ (node.tools || []).join(', ') || '-' }}</dd>
            </div>
            <div v-if="runtimeOf(node.key)" class="flex gap-1.5">
              <dt class="shrink-0 text-zinc-600">source</dt>
              <dd class="truncate font-mono text-emerald-400">{{ runtimeOf(node.key)?.source }}</dd>
            </div>
          </dl>
        </div>
      </div>

      <!-- 模式、边与执行入口 -->
      <div class="mt-4 flex flex-wrap items-center gap-2 border-t border-white/[0.06] pt-4">
        <span class="text-[10px] uppercase tracking-wide text-zinc-600">执行模式</span>
        <span
          v-for="chip in modeChips"
          :key="chip.mode"
          :class="
            cn(
              'rounded-md px-2 py-1 text-[11px]',
              chip.active ? 'bg-[#4F46E5]/15 text-[#7C3AED]' : 'bg-white/[0.04] text-zinc-400'
            )
          "
        >
          {{ chip.label }} · {{ chip.keys.length }} 节点
        </span>
        <span class="ml-auto text-[10px] text-zinc-600">
          条件派发 {{ dispatchEdges.length }} 条 · 回环 {{ loopEdges.length }} 条 · 工具
          {{ (graph?.tools || []).length }} 个 · MCP {{ graph?.mcp?.protocolVersion || '-' }}
        </span>
        <button
          type="button"
          :disabled="running"
          class="flex items-center gap-1.5 rounded-lg bg-[#4F46E5]/15 px-3 py-2 text-xs font-medium text-[#7C3AED] transition-colors hover:bg-[#4F46E5]/25 disabled:cursor-not-allowed disabled:opacity-60"
          @click="executeGraph"
        >
          <Loader2 v-if="running" class="h-3.5 w-3.5 animate-spin" />
          <PlayCircle v-else class="h-3.5 w-3.5" />
          {{ running ? '编排执行中…' : '执行一次编排' }}
        </button>
      </div>

      <p v-if="runError" class="mt-2 rounded-lg bg-red-400/5 px-3 py-2 text-xs text-red-400">
        {{ runError }}
      </p>

      <!-- 最近一次编排结果 -->
      <div v-if="runtime" class="mt-4 rounded-xl border border-white/[0.06] bg-white/[0.02] p-4">
        <div class="flex flex-wrap items-center gap-2 text-xs">
          <span class="font-medium text-white">编排结果</span>
          <span class="rounded-md bg-emerald-400/10 px-2 py-0.5 text-[10px] text-emerald-400">
            {{ runtime.status }}
          </span>
          <span class="rounded-md bg-white/[0.06] px-2 py-0.5 text-[10px] text-zinc-300">
            引擎 {{ runtime.engine }}
          </span>
          <span class="rounded-md bg-white/[0.06] px-2 py-0.5 text-[10px] text-zinc-300">
            模式 {{ runtime.mode }}
          </span>
          <span class="rounded-md bg-white/[0.06] px-2 py-0.5 text-[10px] text-zinc-300">
            步数 {{ runtime.steps }}
          </span>
          <span class="rounded-md bg-white/[0.06] px-2 py-0.5 text-[10px] text-zinc-300">
            耗时 {{ runtime.latencyMs }}ms
          </span>
          <span class="truncate rounded-md bg-white/[0.06] px-2 py-0.5 font-mono text-[10px] text-zinc-500">
            {{ runtime.runId }}
          </span>
        </div>
        <p v-if="runtime.summary" class="mt-2 text-xs text-zinc-400">{{ runtime.summary }}</p>

        <div class="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-4">
          <div v-for="out in runtime.agents" :key="out.node" class="rounded-lg bg-white/[0.03] p-3">
            <p class="text-xs font-medium text-white">{{ out.title || out.agent }}</p>
            <p class="mt-1 font-mono text-[10px] text-zinc-500">
              {{ out.node }} · {{ out.source }} · {{ out.latencyMs }}ms
            </p>
            <p class="mt-1.5 text-[11px] leading-relaxed text-zinc-400">{{ out.summary }}</p>
          </div>
        </div>

        <div class="mt-3 space-y-1 rounded-lg bg-black/20 p-3 font-mono text-[10px] text-zinc-500">
          <div v-for="(evt, i) in runtime.timeline" :key="i" class="flex gap-2">
            <span class="shrink-0 text-zinc-600">{{ evt.ts.split('T')[1].slice(0, 8) }}</span>
            <span class="shrink-0 text-[#7C3AED]">{{ labelOf(evt.type) }}</span>
            <span class="truncate text-zinc-400">{{ evt.agent || evt.node || evt.mode || '' }}</span>
          </div>
        </div>
      </div>
      </template>
    </div>

    <div class="grid grid-cols-1 gap-6 lg:grid-cols-3">
      <!-- Agent List -->
      <div class="lg:col-span-1 space-y-3">
        <div
          v-if="agentsLoading"
          class="flex items-center justify-center gap-2 rounded-xl border border-white/[0.06] bg-[#141420] py-12 text-xs text-zinc-500"
        >
          <Loader2 class="h-4 w-4 animate-spin text-[#4F46E5]" />
          正在加载 Agent 列表…
        </div>

        <div
          v-else-if="agentsError"
          class="rounded-xl border border-red-500/25 bg-red-500/5 px-4 py-6 text-center text-xs text-red-400"
        >
          {{ agentsError }}
        </div>

        <div
          v-else-if="agents.length === 0"
          class="rounded-xl border border-white/[0.06] bg-[#141420] px-4 py-12 text-center text-xs text-zinc-500"
        >
          暂无 Agent 数据
        </div>
        <button
          v-for="agent in agents"
          :key="agent.id"
          type="button"
          :class="
            cn(
              'w-full rounded-xl border p-4 text-left transition-all',
              selectedAgent === agent.id
                ? 'border-[#4F46E5]/30 bg-[#4F46E5]/5'
                : 'border-white/[0.06] bg-[#141420] hover:border-white/[0.12]'
            )
          "
          @click="selectedAgent = agent.id"
        >
          <div class="flex items-center gap-3">
            <div
              :class="
                cn(
                  'flex h-10 w-10 items-center justify-center rounded-lg bg-gradient-to-br',
                  agentConfig[agent.type].gradient
                )
              "
            >
              <component :is="agentConfig[agent.type].icon" class="h-5 w-5 text-white" />
            </div>
            <div class="flex-1 min-w-0">
              <h3 class="text-sm font-medium text-white truncate">{{ agent.name }}</h3>
              <div class="flex items-center gap-1.5 mt-0.5">
                <component
                  :is="statusConfig[agent.status].icon"
                  :class="cn('h-3 w-3', statusConfig[agent.status].color)"
                />
                <span :class="cn('text-xs', statusConfig[agent.status].color)">
                  {{ statusConfig[agent.status].label }}
                </span>
              </div>
            </div>
            <ChevronRight class="h-4 w-4 text-zinc-600" />
          </div>
        </button>
      </div>

      <!-- Agent Detail -->
      <div class="lg:col-span-2">
        <div v-if="selected" class="space-y-5">
          <!-- Agent Info -->
          <div class="rounded-xl border border-white/[0.06] bg-[#141420] p-5">
            <div class="flex items-center justify-between mb-4">
              <div class="flex items-center gap-3">
                <div
                  :class="
                    cn(
                      'flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br',
                      agentConfig[selected.type].gradient
                    )
                  "
                >
                  <component :is="agentConfig[selected.type].icon" class="h-6 w-6 text-white" />
                </div>
                <div>
                  <h2 class="text-lg font-semibold text-white">{{ selected.name }}</h2>
                  <p class="text-xs text-zinc-500">{{ selected.description }}</p>
                </div>
              </div>
              <div class="flex gap-2">
                <button
                  type="button"
                  class="flex items-center gap-1.5 rounded-lg bg-white/[0.04] px-3 py-2 text-xs text-zinc-400 hover:bg-white/[0.08]"
                >
                  <Pause v-if="selected.status === 'running'" class="h-3.5 w-3.5" />
                  <Play v-else class="h-3.5 w-3.5" />
                  {{ selected.status === 'running' ? '暂停' : '启动' }}
                </button>
                <button
                  type="button"
                  class="flex items-center gap-1.5 rounded-lg bg-white/[0.04] px-3 py-2 text-xs text-zinc-400 hover:bg-white/[0.08]"
                >
                  <RefreshCw class="h-3.5 w-3.5" />
                  重启
                </button>
              </div>
            </div>

            <!-- 该 Agent 在编排图中的节点信息 -->
            <div
              v-if="selectedNode"
              class="mb-4 flex flex-wrap items-center gap-x-3 gap-y-1.5 rounded-lg bg-white/[0.02] px-3 py-2 text-[10px] text-zinc-500"
            >
              <span class="rounded bg-white/[0.06] px-1.5 py-0.5 font-mono text-zinc-300">
                {{ selectedNode.node }}
              </span>
              <span>skill: <span class="font-mono text-zinc-400">{{ selectedNode.skill }}</span></span>
              <span>prompt: <span class="font-mono text-zinc-400">{{ selectedNode.prompt }}</span></span>
              <span>tools: {{ (selectedNode.tools || []).length }} 个</span>
              <span v-if="runtimeOf(selectedNode.key)" class="text-emerald-400">
                最近执行 {{ runtimeOf(selectedNode.key)?.latencyMs }}ms · {{ runtimeOf(selectedNode.key)?.source }}
              </span>
            </div>

            <!-- Metrics -->
            <div class="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div v-for="m in selected.metrics" :key="m.label" class="rounded-lg bg-white/[0.02] p-3">
                <p class="text-[10px] text-zinc-500">{{ m.label }}</p>
                <div class="mt-1 flex items-center gap-1.5">
                  <span class="text-lg font-bold text-white">{{ m.value }}</span>
                  <ArrowUpRight v-if="m.trend === 'up'" class="h-3 w-3 text-emerald-400" />
                  <ArrowDownRight v-if="m.trend === 'down'" class="h-3 w-3 text-red-400" />
                </div>
                <p
                  v-if="m.change !== undefined && m.change !== 0"
                  :class="cn('text-[10px]', m.change > 0 ? 'text-emerald-400' : 'text-red-400')"
                >
                  {{ m.change > 0 ? '+' : '' }}{{ m.change }}%
                </p>
              </div>
            </div>
          </div>

          <!-- Logs -->
          <div class="rounded-xl border border-white/[0.06] bg-[#141420] p-5">
            <h3 class="mb-3 text-sm font-medium text-white">运行日志</h3>
            <div class="space-y-2">
              <div
                v-for="log in selected.logs"
                :key="log.id"
                class="flex items-start gap-3 rounded-lg bg-white/[0.02] px-3 py-2.5"
              >
                <span class="shrink-0 font-mono text-[10px] text-zinc-600">
                  {{ log.timestamp.split(' ')[1] }}
                </span>
                <span
                  :class="
                    cn('shrink-0 text-[10px] font-medium uppercase', logLevelColors[log.level])
                  "
                >
                  [{{ log.level }}]
                </span>
                <span class="text-xs text-zinc-300">{{ log.message }}</span>
              </div>
            </div>
          </div>
        </div>

        <div
          v-else
          class="flex h-full items-center justify-center rounded-xl border border-white/[0.06] bg-[#141420]"
        >
          <div class="text-center">
            <Brain class="mx-auto h-12 w-12 text-zinc-700 mb-3" />
            <p class="text-sm text-zinc-500">选择一个 Agent 查看详情</p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>