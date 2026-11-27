<script setup lang="ts">
import { ref, watch } from 'vue';
import { AlertCircle, Send, ShoppingBag, Sparkles } from 'lucide-vue-next';
import type { ChatMessage } from '@/lib/types';
import { chatService } from '@/lib/services/api';
import MessageBubble from '@/components/shopping-assistant/MessageBubble.vue';

// 快捷问题
const quickQuestions = [
  '帮我推荐一款性价比高的蓝牙耳机',
  '对比蓝牙耳机和智能手表哪个更值得买',
  '最近有什么降价商品？',
  '空气炸锅哪款评价最好？',
];

const messages = ref<ChatMessage[]>([
  {
    id: 'welcome',
    role: 'assistant',
    content:
      '你好！我是你的 AI 购物助手。我可以帮你推荐商品、对比参数、分析评价、设置降价提醒。有什么我可以帮你的吗？',
    timestamp: new Date().toISOString(),
  },
]);
const input = ref('');
const isLoading = ref(false);
// 后端连接状态：null=尚未发起请求，true=最近一次流式成功，false=最近一次失败
const online = ref<boolean | null>(null);
// 接口错误提示（明确告知失败原因，不再静默替换为模板话术）
const errorText = ref<string | null>(null);
const messagesEndRef = ref<HTMLDivElement | null>(null);
// 会话 ID：整个页面生命周期内保持不变，用于后端多轮记忆
const sessionId = `sess-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

// 消息更新后自动滚动到底部
watch(
  messages,
  () => {
    messagesEndRef.value?.scrollIntoView({ behavior: 'smooth' });
  },
  { flush: 'post' }
);

const handleSend = async (text?: string) => {
  const messageText = text || input.value;
  if (!messageText.trim() || isLoading.value) return;

  const userMessage: ChatMessage = {
    id: `user-${Date.now()}`,
    role: 'user',
    content: messageText,
    timestamp: new Date().toISOString(),
  };

  messages.value = [...messages.value, userMessage];
  input.value = '';
  isLoading.value = true;
  errorText.value = null;

  // 预创建助手消息占位：流式期间显示「正在思考...」，delta 到达后逐字填充
  const assistantId = `assistant-${Date.now()}`;
  messages.value = [
    ...messages.value,
    {
      id: assistantId,
      role: 'assistant',
      content: '',
      timestamp: new Date().toISOString(),
    },
  ];

  const fillError = (err?: Error) => {
    const detail = err?.message || '请求失败，请稍后重试。';
    online.value = false;
    errorText.value = detail;
    messages.value = messages.value.map((m) =>
      m.id === assistantId ? { ...m, content: m.content || `请求失败：${detail}` } : m
    );
  };

  try {
    await chatService.sendMessageStream(messageText, sessionId, {
      onDelta: (chunk) => {
        messages.value = messages.value.map((m) =>
          m.id === assistantId ? { ...m, content: m.content + chunk } : m
        );
      },
      onProducts: (products) => {
        messages.value = messages.value.map((m) =>
          m.id === assistantId ? { ...m, productRecommendations: products } : m
        );
      },
      onDone: () => {
        online.value = true;
      },
      onError: (err) => fillError(err),
    });
  } catch (err) {
    fillError(err instanceof Error ? err : undefined);
  } finally {
    isLoading.value = false;
  }
};

// 输入框同步
const onInputChange = (e: Event) => {
  input.value = (e.target as HTMLInputElement).value;
};

// Enter 发送（Shift+Enter 换行）
const onKeyDown = (e: KeyboardEvent) => {
  if (e.key === 'Enter' && !e.shiftKey) handleSend();
};
</script>

<template>
  <div class="flex h-full flex-col">
    <!-- Header -->
    <div class="border-b border-white/[0.06] bg-[#0D0D14] px-6 py-4">
      <div class="flex items-center gap-3">
        <div
          class="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#FF4906] to-[#FF7A3D]"
        >
          <ShoppingBag class="h-5 w-5 text-white" />
        </div>
        <div>
          <h1 class="text-lg font-semibold text-white">AI 购物助手</h1>
          <p class="text-xs text-zinc-500">智能对话式选购，您的专属购物顾问</p>
        </div>
        <div class="ml-auto flex items-center gap-2">
          <span
            :class="
              online === false
                ? 'flex items-center gap-1.5 rounded-full bg-red-500/10 px-3 py-1 text-xs text-red-400'
                : online === null
                  ? 'flex items-center gap-1.5 rounded-full bg-white/[0.06] px-3 py-1 text-xs text-zinc-400'
                  : 'flex items-center gap-1.5 rounded-full bg-emerald-500/10 px-3 py-1 text-xs text-emerald-400'
            "
          >
            <span
              :class="
                online === false
                  ? 'h-1.5 w-1.5 rounded-full bg-red-400'
                  : online === null
                    ? 'h-1.5 w-1.5 rounded-full bg-zinc-500'
                    : 'h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse'
              "
            />
            {{ online === false ? '后端未连接' : online === null ? '待连接' : 'AI 在线' }}
          </span>
        </div>
      </div>
    </div>

    <!-- 接口错误提示（来自后端真实错误响应） -->
    <div
      v-if="errorText"
      class="mx-6 mt-4 flex items-start gap-2 rounded-lg border border-red-500/25 bg-red-500/5 px-3 py-2.5 text-xs text-red-400"
    >
      <AlertCircle class="mt-0.5 h-3.5 w-3.5 shrink-0" />
      <div class="flex-1">
        <p>{{ errorText }}</p>
        <p class="mt-0.5 text-zinc-500">请确认后端服务已启动（默认 http://localhost:8000）</p>
      </div>
      <button
        type="button"
        class="shrink-0 text-zinc-500 transition-colors hover:text-zinc-300"
        @click="errorText = null"
      >
        关闭
      </button>
    </div>

    <!-- Messages -->
    <div class="flex-1 overflow-y-auto px-6 py-6">
      <div class="mx-auto max-w-3xl space-y-6">
        <MessageBubble v-for="msg in messages" :key="msg.id" :message="msg" />
        <div ref="messagesEndRef" />
      </div>
    </div>

    <!-- Quick Questions -->
    <div class="border-t border-white/[0.06] px-6 py-3">
      <div class="mx-auto flex max-w-3xl items-center gap-2 overflow-x-auto">
        <Sparkles class="h-3.5 w-3.5 shrink-0 text-zinc-600" />
        <button
          v-for="q in quickQuestions"
          :key="q"
          :disabled="isLoading"
          class="shrink-0 rounded-full border border-white/[0.06] bg-white/[0.02] px-3 py-1.5 text-xs text-zinc-400 transition-colors hover:border-[#FF4906]/30 hover:text-zinc-200 disabled:opacity-50"
          @click="handleSend(q)"
        >
          {{ q }}
        </button>
      </div>
    </div>

    <!-- Input -->
    <div class="border-t border-white/[0.06] bg-[#0D0D14] px-6 py-4">
      <div class="mx-auto flex max-w-3xl items-center gap-3">
        <input
          type="text"
          :value="input"
          placeholder="输入您的问题，如：帮我推荐一款蓝牙耳机..."
          :disabled="isLoading"
          class="flex-1 rounded-xl border border-white/[0.08] bg-[#1E1E2E] px-4 py-3 text-sm text-white placeholder:text-zinc-600 focus:border-[#FF4906]/50 focus:outline-none focus:ring-1 focus:ring-[#FF4906]/20"
          @input="onInputChange"
          @keydown="onKeyDown"
        />
        <button
          :disabled="!input.trim() || isLoading"
          class="flex h-11 w-11 items-center justify-center rounded-xl bg-[#FF4906] text-white transition-all hover:bg-[#E64005] disabled:opacity-40 disabled:hover:bg-[#FF4906]"
          @click="handleSend()"
        >
          <Send class="h-4 w-4" />
        </button>
      </div>
    </div>
  </div>
</template>
