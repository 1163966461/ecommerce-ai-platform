<script setup lang="ts">
import type { Component } from 'vue';
import { RouterLink } from 'vue-router';
import { ArrowUpRight } from 'lucide-vue-next';
import { cn } from '@/lib/utils';

// 模块入口卡片
defineProps<{
  title: string;
  description: string;
  href: string;
  icon: Component;
  gradient: string;
  features: { icon: Component; label: string }[];
}>();
</script>

<template>
  <RouterLink
    :to="href"
    class="group relative overflow-hidden rounded-2xl border border-white/[0.06] bg-[#141420] p-6 transition-all duration-300 hover:border-white/[0.12] hover:shadow-[0_8px_40px_rgba(0,0,0,0.3)]"
  >
    <!-- Background gradient -->
    <div
      :class="
        cn(
          'absolute -right-8 -top-8 h-32 w-32 rounded-full opacity-20 blur-3xl transition-opacity group-hover:opacity-30',
          gradient
        )
      "
    />

    <div class="relative">
      <div :class="cn('mb-4 flex h-12 w-12 items-center justify-center rounded-xl', gradient)">
        <component :is="icon" class="h-6 w-6 text-white" />
      </div>
      <h3 class="text-lg font-semibold text-white">{{ title }}</h3>
      <p class="mt-1.5 text-sm text-zinc-500 leading-relaxed">{{ description }}</p>

      <div class="mt-5 grid grid-cols-2 gap-2">
        <div
          v-for="f in features"
          :key="f.label"
          class="flex items-center gap-2 rounded-lg bg-white/[0.03] px-3 py-2 text-xs text-zinc-400 transition-colors group-hover:text-zinc-300"
        >
          <component :is="f.icon" class="h-3.5 w-3.5 text-[#4F46E5]/70" />
          <span>{{ f.label }}</span>
        </div>
      </div>

      <div
        class="mt-5 flex items-center gap-1 text-sm font-medium text-[#4F46E5] opacity-0 transition-opacity group-hover:opacity-100"
      >
        进入模块
        <ArrowUpRight class="h-4 w-4" />
      </div>
    </div>
  </RouterLink>
</template>