<script setup lang="ts">
import { computed } from 'vue';

// 简易价格趋势图
const props = defineProps<{
  data: { date: string; price: number }[];
  currentPrice: number;
}>();

const width = 200;
const height = 80;
const padding = 4;

// 将价格线性映射为画布坐标
const points = computed(() => {
  const data = props.data;
  const maxPrice = Math.max(...data.map((d) => d.price));
  const minPrice = Math.min(...data.map((d) => d.price));
  const range = maxPrice - minPrice || 1;
  return data.map((d, i) => ({
    x: padding + (i / (data.length - 1)) * (width - padding * 2),
    y: padding + ((maxPrice - d.price) / range) * (height - padding * 2),
  }));
});

const pathD = computed(() =>
  points.value.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ')
);

const areaD = computed(() => {
  const pts = points.value;
  if (pts.length === 0) return '';
  return `${pathD.value} L ${pts[pts.length - 1].x} ${height} L ${pts[0].x} ${height} Z`;
});

const lastPoint = computed(() => points.value[points.value.length - 1]);
</script>

<template>
  <svg v-if="data.length > 0" viewBox="0 0 200 80" class="h-20 w-full">
    <defs>
      <linearGradient id="priceGradient" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#4F46E5" stop-opacity="0.3" />
        <stop offset="100%" stop-color="#4F46E5" stop-opacity="0" />
      </linearGradient>
    </defs>
    <!-- 面积 -->
    <path :d="areaD" fill="url(#priceGradient)" />
    <!-- 折线 -->
    <path :d="pathD" fill="none" stroke="#4F46E5" stroke-width="2" stroke-linecap="round" />
    <!-- 当前价标记点 -->
    <circle :cx="lastPoint.x" :cy="lastPoint.y" r="3" fill="#4F46E5" />
  </svg>
</template>