<script setup lang="ts">
import { AlertCircle, Loader2, Search } from 'lucide-vue-next';

/* 页面数据三态：加载中 / 接口失败 / 空数据。
 * 三者皆无时渲染默认插槽内容；接口失败只提示，不伪造数据。 */
defineProps<{
  loading?: boolean;
  error?: string | null;
  empty?: boolean;
  loadingText?: string;
  emptyText?: string;
}>();
</script>

<template>
  <div
    v-if="loading"
    class="flex flex-col items-center justify-center rounded-xl border border-white/[0.06] bg-[#141420] py-20"
  >
    <Loader2 class="h-8 w-8 animate-spin text-[#4F46E5]" />
    <p class="mt-4 text-sm text-zinc-500">{{ loadingText || '正在加载后端数据…' }}</p>
  </div>

  <div
    v-else-if="error"
    class="flex flex-col items-center justify-center rounded-xl border border-red-500/25 bg-red-500/5 py-20"
  >
    <AlertCircle class="h-8 w-8 text-red-400" />
    <p class="mt-3 text-sm text-red-400">{{ error }}</p>
    <p class="mt-1 text-xs text-zinc-500">
      请确认后端服务已启动（默认 http://localhost:8000）
    </p>
  </div>

  <div
    v-else-if="empty"
    class="flex flex-col items-center justify-center rounded-xl border border-white/[0.06] bg-[#141420] py-20"
  >
    <Search class="h-8 w-8 text-zinc-700" />
    <p class="mt-3 text-sm text-zinc-500">{{ emptyText || '暂无数据' }}</p>
  </div>

  <slot v-else />
</template>