<script setup lang="ts">
import { Star } from 'lucide-vue-next';
import { cn } from '@/lib/utils';
import type { Review } from '@/lib/types';
import AspectScore from '@/components/shopping-assistant/AspectScore.vue';

// 评价卡片
defineProps<{ review: Review }>();

const sentimentColor: Record<Review['sentiment'], string> = {
  positive: 'border-emerald-500/20 bg-emerald-500/5',
  neutral: 'border-zinc-500/20 bg-zinc-500/5',
  negative: 'border-red-500/20 bg-red-500/5',
};

const sentimentLabel: Record<Review['sentiment'], { text: string; color: string }> = {
  positive: { text: '好评', color: 'text-emerald-400' },
  neutral: { text: '中评', color: 'text-zinc-400' },
  negative: { text: '差评', color: 'text-red-400' },
};
</script>

<template>
  <div :class="cn('rounded-xl border p-4', sentimentColor[review.sentiment])">
    <div class="flex items-center gap-3 mb-3">
      <img :src="review.avatar" alt="" class="h-8 w-8 rounded-full" />
      <div class="flex-1">
        <div class="flex items-center gap-2">
          <span class="text-sm font-medium text-white">{{ review.userName }}</span>
          <span :class="cn('text-xs', sentimentLabel[review.sentiment].color)">
            {{ sentimentLabel[review.sentiment].text }}
          </span>
        </div>
        <div class="flex items-center gap-1 mt-0.5">
          <Star
            v-for="n in 5"
            :key="n"
            :class="cn('h-3 w-3', n - 1 < review.rating ? 'fill-yellow-400 text-yellow-400' : 'text-zinc-700')"
          />
          <span class="ml-2 text-[10px] text-zinc-600">{{ review.createdAt }}</span>
        </div>
      </div>
    </div>

    <p class="text-sm text-zinc-300 leading-relaxed mb-3">{{ review.content }}</p>

    <!-- AI 拆解维度 -->
    <div class="space-y-2 rounded-lg bg-black/20 p-3">
      <p class="text-[10px] font-medium text-zinc-500 uppercase tracking-wider">AI 评价拆解</p>
      <AspectScore v-for="aspect in review.aspects" :key="aspect.label" :aspect="aspect" />
    </div>
  </div>
</template>