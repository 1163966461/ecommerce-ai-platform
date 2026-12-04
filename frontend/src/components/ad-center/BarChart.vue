<script setup lang="ts">
import { computed } from 'vue';

// 柱状图
const props = defineProps<{ data: number[]; labels: string[] }>();

const max = computed(() => Math.max(...props.data));
</script>

<template>
  <div class="flex items-end gap-2 h-32">
    <div v-for="(v, i) in data" :key="i" class="flex flex-1 flex-col items-center gap-1">
      <span class="text-[10px] text-zinc-500 font-mono">{{ v }}</span>
      <div
        class="w-full rounded-t bg-gradient-to-t from-[#4F46E5] to-[#7C3AED] transition-all"
        :style="{ height: (v / max) * 100 + '%', minHeight: '4px' }"
      />
      <span class="text-[10px] text-zinc-600">{{ labels[i] }}</span>
    </div>
  </div>
</template>