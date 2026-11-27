<script setup lang="ts">
import { ref } from 'vue';
import { RouterLink, useRoute } from 'vue-router';
import {
  BarChart3,
  Bell,
  Brain,
  ChevronLeft,
  ChevronRight,
  GitCompare,
  Home,
  LayoutDashboard,
  MessageCircle,
  Rocket,
  Star,
  Zap,
} from 'lucide-vue-next';
import { cn } from '@/lib/utils';

const navGroups = [
  {
    label: '概览',
    items: [{ label: '首页', href: '/', icon: Home }],
  },
  {
    label: 'AI 购物助手',
    items: [
      { label: '智能对话', href: '/shopping-assistant', icon: MessageCircle },
      { label: '降价提醒', href: '/shopping-assistant/price-alert', icon: Bell },
      { label: '评价拆解', href: '/shopping-assistant/review-analysis', icon: Star },
      { label: '参数比对', href: '/shopping-assistant/compare', icon: GitCompare },
    ],
  },
  {
    label: '磁力金牛 AI 投放',
    items: [
      { label: '投放中枢', href: '/ad-center', icon: LayoutDashboard },
      { label: 'Agent 管理', href: '/ad-center/agents', icon: Brain },
      { label: '数据看板', href: '/ad-center/dashboard', icon: BarChart3 },
    ],
  },
  {
    label: 'AI 一键推广',
    items: [{ label: '一键推广', href: '/auto-promote', icon: Rocket }],
  },
];

const route = useRoute();
const collapsed = ref(false);
</script>

<template>
  <aside
    :class="
      cn(
        'flex h-screen flex-col border-r border-white/[0.06] bg-[#0D0D14] transition-all duration-300',
        collapsed ? 'w-[68px]' : 'w-[240px]'
      )
    "
  >
    <!-- Logo -->
    <div class="flex h-16 items-center gap-3 border-b border-white/[0.06] px-4">
      <div
        class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-[#FF4906] to-[#FF7A3D]"
      >
        <Zap class="h-5 w-5 text-white" />
      </div>
      <div v-if="!collapsed" class="overflow-hidden">
        <h1 class="truncate text-sm font-semibold text-white">快手电商 AI</h1>
        <p class="truncate text-[10px] text-zinc-500">智能商业平台</p>
      </div>
    </div>

    <!-- Navigation -->
    <nav class="flex-1 overflow-y-auto px-3 py-4">
      <div v-for="group in navGroups" :key="group.label" class="mb-6">
        <p
          v-if="!collapsed"
          class="mb-2 px-3 text-[11px] font-medium uppercase tracking-wider text-zinc-600"
        >
          {{ group.label }}
        </p>
        <div class="space-y-0.5">
          <RouterLink
            v-for="item in group.items"
            :key="item.href"
            :to="item.href"
            :class="
              cn(
                'flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-all duration-150',
                route.path === item.href
                  ? 'bg-[#FF4906]/10 text-[#FF4906]'
                  : 'text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-200'
              )
            "
          >
            <component
              :is="item.icon"
              :class="cn('h-4 w-4 shrink-0', route.path === item.href && 'text-[#FF4906]')"
            />
            <span v-if="!collapsed" class="truncate">{{ item.label }}</span>
          </RouterLink>
        </div>
      </div>
    </nav>

    <!-- Collapse Toggle -->
    <div class="border-t border-white/[0.06] p-3">
      <button
        type="button"
        class="flex w-full items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs text-zinc-500 transition-colors hover:bg-white/[0.04] hover:text-zinc-300"
        @click="collapsed = !collapsed"
      >
        <template v-if="collapsed">
          <ChevronRight class="h-4 w-4" />
        </template>
        <template v-else>
          <ChevronLeft class="h-4 w-4" />
          <span>收起菜单</span>
        </template>
      </button>
    </div>
  </aside>
</template>