<script setup lang="ts">
import type { Product } from '@/lib/types';

defineProps<{ product: Product }>();
</script>

<template>
  <!-- 商品推荐卡片 -->
  <div
    class="flex gap-3 rounded-lg border border-white/[0.06] bg-white/[0.02] p-3 transition-colors hover:bg-white/[0.04]"
  >
    <img
      :src="product.image"
      :alt="product.name"
      class="h-16 w-16 shrink-0 rounded-lg object-cover"
    />
    <div class="flex-1 min-w-0">
      <h4 class="text-sm font-medium text-white truncate">{{ product.name }}</h4>
      <p class="mt-0.5 text-xs text-zinc-500">{{ product.shop }}</p>
      <div class="mt-1.5 flex items-center gap-2">
        <span class="text-sm font-bold text-[#FF4906]">¥{{ product.price }}</span>
        <span class="text-xs text-zinc-600 line-through">¥{{ product.originalPrice }}</span>
        <span class="rounded bg-emerald-500/10 px-1.5 py-0.5 text-[10px] text-emerald-400">
          {{ Math.round((1 - product.price / product.originalPrice) * 100) }}% OFF
        </span>
      </div>
    </div>
  </div>
</template>