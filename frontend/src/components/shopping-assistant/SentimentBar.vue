<script setup lang="ts">
import { Minus, ThumbsDown, ThumbsUp } from 'lucide-vue-next';

// 情感分布条
defineProps<{ positive: number; negative: number; neutral: number }>();
</script>

<template>
  <div class="space-y-3">
    <div class="flex h-3 overflow-hidden rounded-full">
      <div class="bg-emerald-500 transition-all" :style="{ width: positive + '%' }" />
      <div class="bg-zinc-600 transition-all" :style="{ width: neutral + '%' }" />
      <div class="bg-red-500 transition-all" :style="{ width: negative + '%' }" />
    </div>
    <div class="flex justify-between text-xs">
      <span class="flex items-center gap-1.5 text-emerald-400">
        <ThumbsUp class="h-3 w-3" /> 好评 {{ positive }}%
      </span>
      <span class="flex items-center gap-1.5 text-zinc-500">
        <Minus class="h-3 w-3" /> 中评 {{ neutral }}%
      </span>
      <span class="flex items-center gap-1.5 text-red-400">
        <ThumbsDown class="h-3 w-3" /> 差评 {{ negative }}%
      </span>
    </div>
  </div>
</template>