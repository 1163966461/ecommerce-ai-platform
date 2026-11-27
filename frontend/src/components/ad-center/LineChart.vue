<script setup lang="ts">
import { computed } from 'vue';

// 简易折线图
const props = defineProps<{ data: number[]; color: string }>();

const h = 60;
const w = 200;
const pad = 4;

const points = computed(() => {
  const max = Math.max(...props.data);
  const min = Math.min(...props.data);
  const range = max - min || 1;

  return props.data.map((v, i) => ({
    x: pad + (i / (props.data.length - 1)) * (w - pad * 2),
    y: pad + ((max - v) / range) * (h - pad * 2),
  }));
});

const pathD = computed(() =>
  points.value.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ')
);
</script>

<template>
  <svg :viewBox="`0 0 ${w} ${h}`" class="h-16 w-full">
    <path
      :d="`${pathD} L ${points[points.length - 1].x} ${h} L ${points[0].x} ${h} Z`"
      :fill="color"
      fill-opacity="0.1"
    />
    <path :d="pathD" fill="none" :stroke="color" stroke-width="2" stroke-linecap="round" />
  </svg>
</template>