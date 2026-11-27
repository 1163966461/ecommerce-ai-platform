<script setup lang="ts">
import { cn } from '@/lib/utils';
import type { ReviewAspect } from '@/lib/types';

// 维度评分
defineProps<{ aspect: ReviewAspect }>();

const colorMap: Record<ReviewAspect['sentiment'], string> = {
  positive: 'bg-emerald-500',
  neutral: 'bg-zinc-500',
  negative: 'bg-red-500',
};
</script>

<template>
  <div class="flex items-center gap-3">
    <span class="w-16 text-xs text-zinc-400">{{ aspect.label }}</span>
    <div class="flex-1 h-2 rounded-full bg-white/[0.04]">
      <div
        :class="cn('h-full rounded-full transition-all', colorMap[aspect.sentiment])"
        :style="{ width: aspect.score * 100 + '%' }"
      />
    </div>
    <span class="w-10 text-right text-xs font-mono text-zinc-500">
      {{ Math.round(aspect.score * 100) }}
    </span>
  </div>
</template>