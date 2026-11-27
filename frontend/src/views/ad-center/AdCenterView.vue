<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { Megaphone } from 'lucide-vue-next';
import type { Agent, CampaignPlan } from '@/lib/types';
import { agentService, campaignService } from '@/lib/services/api';
import DataState from '@/components/common/DataState.vue';
import AgentNode from '@/components/ad-center/AgentNode.vue';
import CampaignCard from '@/components/ad-center/CampaignCard.vue';

const agents = ref<Agent[]>([]);
const campaigns = ref<CampaignPlan[]>([]);

// 加载中 / 接口错误 两态；接口不可用时只提示，不伪造数据
const loading = ref(true);
const error = ref<string | null>(null);

const load = async () => {
  loading.value = true;
  error.value = null;
  try {
    const [agentList, campaignList] = await Promise.all([
      agentService.getAgents(),
      campaignService.getCampaigns(),
    ]);
    agents.value = agentList;
    campaigns.value = campaignList;
  } catch (err) {
    agents.value = [];
    campaigns.value = [];
    error.value = err instanceof Error ? err.message : '加载投放中枢数据失败';
  } finally {
    loading.value = false;
  }
};

onMounted(load);
</script>

<template>
  <div class="p-6 lg:p-8">
    <!-- Header -->
    <div class="mb-8 flex items-center justify-between">
      <div class="flex items-center gap-3">
        <div
          class="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#3B82F6] to-[#60A5FA]"
        >
          <Megaphone class="h-5 w-5 text-white" />
        </div>
        <div>
          <h1 class="text-xl font-bold text-white">磁力金牛 AI 投放中枢</h1>
          <p class="text-sm text-zinc-500">四大 Agent 协同，智能广告投放决策系统</p>
        </div>
      </div>
    </div>

    <DataState
      :loading="loading"
      :error="error"
      :empty="agents.length === 0 && campaigns.length === 0"
      loading-text="正在加载投放中枢数据…"
      empty-text="暂无投放数据，请先创建投放计划"
    >
      <!-- Agent Architecture -->
      <div class="mb-8">
        <div class="mb-4 flex items-center justify-between">
          <h2 class="text-sm font-semibold text-white">Agent 协同架构</h2>
          <div class="flex items-center gap-2 text-xs text-zinc-500">
            <span class="flex items-center gap-1">
              <span class="h-2 w-2 rounded-full bg-blue-400 animate-pulse" /> 运行中
            </span>
            <span class="flex items-center gap-1">
              <span class="h-2 w-2 rounded-full bg-zinc-500" /> 待命
            </span>
            <span class="flex items-center gap-1">
              <span class="h-2 w-2 rounded-full bg-emerald-400" /> 已完成
            </span>
          </div>
        </div>

        <!-- Agent Grid with Flow Lines -->
        <div class="relative rounded-2xl border border-white/[0.06] bg-[#0D0D14] p-6">
          <!-- Connection Lines (SVG) -->
          <svg class="absolute inset-0 h-full w-full pointer-events-none" :style="{ zIndex: 0 }">
            <defs>
              <linearGradient id="flowGradient" x1="0%" y1="0%" x2="100%" y2="0%">
                <stop offset="0%" stop-color="#3B82F6" stop-opacity="0.4" />
                <stop offset="50%" stop-color="#FF4906" stop-opacity="0.6" />
                <stop offset="100%" stop-color="#10B981" stop-opacity="0.4" />
              </linearGradient>
            </defs>
            <!-- Horizontal flow lines -->
            <line
              x1="25%"
              y1="50%"
              x2="50%"
              y2="50%"
              stroke="url(#flowGradient)"
              stroke-width="1"
              stroke-dasharray="4 4"
              opacity="0.3"
            />
            <line
              x1="50%"
              y1="50%"
              x2="75%"
              y2="50%"
              stroke="url(#flowGradient)"
              stroke-width="1"
              stroke-dasharray="4 4"
              opacity="0.3"
            />
          </svg>

          <div class="relative grid grid-cols-2 gap-4 lg:grid-cols-4" :style="{ zIndex: 1 }">
            <AgentNode v-for="(agent, i) in agents" :key="agent.id" :agent="agent" :index="i" />
          </div>

          <!-- Flow Label -->
          <div class="mt-4 flex items-center justify-center gap-2">
            <div
              class="h-px flex-1 bg-gradient-to-r from-transparent via-white/[0.06] to-transparent"
            />
            <span class="text-[10px] text-zinc-600">数据流转方向 →</span>
            <div
              class="h-px flex-1 bg-gradient-to-r from-transparent via-white/[0.06] to-transparent"
            />
          </div>
        </div>
      </div>

      <!-- Campaigns -->
      <div>
        <div class="mb-4 flex items-center justify-between">
          <h2 class="text-sm font-semibold text-white">投放计划</h2>
          <button
            type="button"
            class="rounded-lg bg-[#FF4906] px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[#E64005]"
          >
            新建计划
          </button>
        </div>
        <div v-if="campaigns.length > 0" class="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <CampaignCard v-for="c in campaigns" :key="c.id" :campaign="c" />
        </div>
        <p
          v-else
          class="rounded-xl border border-white/[0.06] bg-[#141420] py-12 text-center text-sm text-zinc-500"
        >
          暂无投放计划
        </p>
      </div>
    </DataState>
  </div>
</template>