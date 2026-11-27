<script setup lang="ts">
import { ref } from 'vue';
import { X } from 'lucide-vue-next';
import type { Product } from '@/lib/types';

// 添加提醒弹窗
const props = defineProps<{ products: Product[] }>();
const emit = defineEmits<{
  close: [];
  add: [productId: string, targetPrice: number];
}>();

const selectedProduct = ref(props.products[0]?.id || '');
const targetPrice = ref('');

const onProductChange = (e: Event) => {
  selectedProduct.value = (e.target as HTMLSelectElement).value;
};

const onPriceInput = (e: Event) => {
  targetPrice.value = (e.target as HTMLInputElement).value;
};

const confirm = () => {
  if (targetPrice.value) {
    emit('add', selectedProduct.value, Number(targetPrice.value));
    emit('close');
  }
};
</script>

<template>
  <div class="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm">
    <div class="w-full max-w-md rounded-2xl border border-white/[0.06] bg-[#141420] p-6">
      <div class="flex items-center justify-between mb-5">
        <h3 class="text-lg font-semibold text-white">设置降价提醒</h3>
        <button class="text-zinc-500 hover:text-zinc-300" @click="emit('close')">
          <X class="h-5 w-5" />
        </button>
      </div>

      <div class="space-y-4">
        <div>
          <label class="mb-1.5 block text-sm text-zinc-400">选择商品</label>
          <select
            :value="selectedProduct"
            class="w-full rounded-lg border border-white/[0.08] bg-[#1E1E2E] px-3 py-2.5 text-sm text-white focus:border-[#FF4906]/50 focus:outline-none"
            @change="onProductChange"
          >
            <option v-for="p in products" :key="p.id" :value="p.id">{{ p.name }} - ¥{{ p.price }}</option>
          </select>
        </div>

        <div>
          <label class="mb-1.5 block text-sm text-zinc-400">期望价格 (¥)</label>
          <input
            type="number"
            :value="targetPrice"
            placeholder="输入期望降价到的价格"
            class="w-full rounded-lg border border-white/[0.08] bg-[#1E1E2E] px-3 py-2.5 text-sm text-white placeholder:text-zinc-600 focus:border-[#FF4906]/50 focus:outline-none"
            @input="onPriceInput"
          />
        </div>

        <button
          class="w-full rounded-lg bg-[#FF4906] py-2.5 text-sm font-medium text-white transition-colors hover:bg-[#E64005]"
          @click="confirm"
        >
          确认设置
        </button>
      </div>
    </div>
  </div>
</template>