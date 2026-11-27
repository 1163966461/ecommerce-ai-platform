<script setup lang="ts">
import type { Component } from 'vue';
import { ArrowDownRight, ArrowUpRight } from 'lucide-vue-next';

// 统计卡片
defineProps<{
  title: string;
  value: string;
  change: string;
  icon: Component;
  trend: 'up' | 'down';
}>();
</script>

<template>
  <div
    class="group rounded-xl border border-white/[0.06] bg-[#141420] p-5 transition-all duration-200 hover:border-[#FF4906]/20 hover:shadow-[0_4px_24px_rgba(255,73,6,0.08)]"
  >
    <div class="flex items-start justify-between">
      <div>
        <p class="text-xs text-zinc-500">{{ title }}</p>
        <p class="mt-2 text-2xl font-bold text-white">{{ value }}</p>
      </div>
      <div class="flex h-10 w-10 items-center justify-center rounded-lg bg-[#FF4906]/10">
        <component :is="icon" class="h-5 w-5 text-[#FF4906]" />
      </div>
    </div>
    <div class="mt-3 flex items-center gap-1.5">
      <ArrowUpRight v-if="trend === 'up'" class="h-3.5 w-3.5 text-emerald-400" />
      <ArrowDownRight v-else class="h-3.5 w-3.5 text-red-400" />
      <span :class="trend === 'up' ? 'text-xs text-emerald-400' : 'text-xs text-red-400'">
        {{ change }}
      </span>
      <span class="text-xs text-zinc-600">较昨日</span>
    </div>
  </div>
</template>