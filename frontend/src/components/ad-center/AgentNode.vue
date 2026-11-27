<script setup lang="ts">
import { markRaw, type Component } from 'vue';
import { ArrowDownRight, ArrowUpRight, Brain, Package, Palette, TrendingUp } from 'lucide-vue-next';
import { cn } from '@/lib/utils';
import type { Agent } from '@/lib/types';

// Agent 节点
defineProps<{ agent: Agent; index: number }>();

// Agent 图标映射
const iconMap: Record<string, Component> = {
  brain: markRaw(Brain),
  palette: markRaw(Palette),
  package: markRaw(Package),
  'trending-up': markRaw(TrendingUp),
};

// Agent 状态配色
const statusColors: Record<Agent['status'], { border: string; dot: string; text: string }> = {
  idle: { border: 'border-zinc-700', dot: 'bg-zinc-500', text: 'text-zinc-400' },
  running: { border: 'border-blue-500/40', dot: 'bg-blue-400 animate-pulse', text: 'text-blue-400' },
  completed: {
    border: 'border-emerald-500/40',
    dot: 'bg-emerald-400',
    text: 'text-emerald-400',
  },
  error: { border: 'border-red-500/40', dot: 'bg-red-400', text: 'text-red-400' },
};
</script>

<template>
  <div
    :class="
      cn(
        'relative rounded-xl border bg-[#141420] p-4 transition-all hover:shadow-lg',
        statusColors[agent.status].border
      )
    "
  >
    <!-- Status dot -->
    <div class="absolute -right-1 -top-1">
      <span :class="cn('flex h-3 w-3 rounded-full', statusColors[agent.status].dot)" />
    </div>

    <div class="flex items-center gap-3 mb-3">
      <div
        :class="
          cn(
            'flex h-9 w-9 items-center justify-center rounded-lg',
            agent.status === 'running' ? 'bg-blue-500/10' : 'bg-white/[0.04]'
          )
        "
      >
        <component
          :is="iconMap[agent.icon] || Brain"
          :class="cn('h-4.5 w-4.5', statusColors[agent.status].text)"
        />
      </div>
      <div class="flex-1 min-w-0">
        <h4 class="text-xs font-medium text-white truncate">{{ agent.name }}</h4>
        <p :class="cn('text-[10px]', statusColors[agent.status].text)">
          {{ agent.status === 'running' ? '运行中' : agent.status === 'idle' ? '待命' : '已完成' }}
        </p>
      </div>
    </div>

    <!-- Metrics -->
    <div class="space-y-2">
      <div
        v-for="m in agent.metrics.slice(0, 2)"
        :key="m.label"
        class="flex items-center justify-between"
      >
        <span class="text-[10px] text-zinc-600">{{ m.label }}</span>
        <div class="flex items-center gap-1">
          <span class="text-xs font-mono text-zinc-300">{{ m.value }}</span>
          <template v-if="m.trend">
            <ArrowUpRight v-if="m.trend === 'up'" class="h-2.5 w-2.5 text-emerald-400" />
            <ArrowDownRight v-else-if="m.trend === 'down'" class="h-2.5 w-2.5 text-red-400" />
          </template>
        </div>
      </div>
    </div>
  </div>
</template>