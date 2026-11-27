<script setup lang="ts">
// 对比雷达图（简化为柱状对比）
defineProps<{
  label: string;
  values: { name: string; value: number; color: string }[];
  maxVal: number;
}>();
</script>

<template>
  <div class="space-y-1.5">
    <p class="text-xs text-zinc-500">{{ label }}</p>
    <div v-for="v in values" :key="v.name" class="flex items-center gap-2">
      <span class="w-20 truncate text-[10px] text-zinc-400">{{ v.name }}</span>
      <div class="flex-1 h-2 rounded-full bg-white/[0.04]">
        <div
          class="h-full rounded-full transition-all duration-500"
          :style="{ width: (v.value / maxVal) * 100 + '%', backgroundColor: v.color }"
        />
      </div>
      <span class="w-8 text-right text-[10px] font-mono text-zinc-500">{{ v.value }}</span>
    </div>
  </div>
</template>