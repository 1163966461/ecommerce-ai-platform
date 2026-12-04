<script setup lang="ts">
import { computed } from 'vue';
import { Bot, Loader2, User } from 'lucide-vue-next';
import { cn } from '@/lib/utils';
import type { ChatMessage } from '@/lib/types';
import ProductCard from '@/components/shopping-assistant/ProductCard.vue';

const props = defineProps<{ message: ChatMessage }>();

const isUser = computed(() => props.message.role === 'user');

// 消息时间：只取时分
const formatTime = (timestamp: string) =>
  new Date(timestamp).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
</script>

<template>
  <!-- 消息气泡 -->
  <div :class="cn('flex gap-3', isUser && 'flex-row-reverse')">
    <div
      :class="
        cn(
          'flex h-8 w-8 shrink-0 items-center justify-center rounded-full',
          isUser ? 'bg-[#4F46E5]/20' : 'bg-blue-500/20'
        )
      "
    >
      <User v-if="isUser" class="h-4 w-4 text-[#4F46E5]" />
      <Bot v-else class="h-4 w-4 text-blue-400" />
    </div>
    <div :class="cn('max-w-[70%] space-y-3', isUser && 'items-end')">
      <div
        :class="
          cn(
            'rounded-2xl px-4 py-3 text-sm leading-relaxed',
            isUser ? 'bg-[#4F46E5] text-white' : 'bg-[#1E1E2E] text-zinc-200 border border-white/[0.06]'
          )
        "
      >
        <template v-if="message.content">
          <p v-for="(line, i) in message.content.split('\n')" :key="i" :class="i > 0 ? 'mt-2' : ''">
            {{ line }}
          </p>
        </template>
        <!-- 流式等待中（首个 delta 到达前） -->
        <div v-else class="flex items-center gap-2 text-zinc-400">
          <Loader2 class="h-4 w-4 animate-spin" />
          正在思考...
        </div>
      </div>
      <div
        v-if="message.productRecommendations && message.productRecommendations.length > 0"
        class="space-y-2"
      >
        <ProductCard v-for="p in message.productRecommendations" :key="p.id" :product="p" />
      </div>
      <p :class="cn('text-[10px] text-zinc-600', isUser ? 'text-right' : 'text-left')">
        {{ formatTime(message.timestamp) }}
      </p>
    </div>
  </div>
</template>