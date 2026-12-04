<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { Check, GitCompare, Loader2, Minus, Trophy } from 'lucide-vue-next';
import { cn } from '@/lib/utils';
import { productService } from '@/lib/services/api';
import type { ComparisonResult, Product } from '@/lib/types';
import ComparisonBar from '@/components/shopping-assistant/ComparisonBar.vue';
import DataState from '@/components/common/DataState.vue';

const products = ref<Product[]>([]);
const selected = ref<string[]>([]);

// 商品列表：来自 GET /api/products
const loading = ref(true);
const error = ref<string | null>(null);

const loadProducts = async () => {
  loading.value = true;
  error.value = null;
  try {
    const list = await productService.getProducts();
    products.value = list;
    // 默认选中前两件商品
    selected.value = list.slice(0, 2).map((p) => p.id);
  } catch (err) {
    products.value = [];
    error.value = err instanceof Error ? err.message : '商品列表加载失败';
  } finally {
    loading.value = false;
  }
};

onMounted(loadProducts);

const toggleProduct = (id: string) => {
  if (selected.value.includes(id)) {
    selected.value = selected.value.filter((p) => p !== id);
    return;
  }
  if (selected.value.length >= 4) return;
  selected.value = [...selected.value, id];
};

const selectedProducts = computed(
  () =>
    selected.value.map((id) => products.value.find((p) => p.id === id)).filter(Boolean) as Product[]
);

// 获取所有规格维度
const allSpecKeys = computed(() =>
  Array.from(new Set(selectedProducts.value.flatMap((p) => Object.keys(p.specs))))
);

// 对比颜色
const colors = ['#4F46E5', '#3B82F6', '#10B981', '#F59E0B'];

// 基本信息对比行（全部取自后端返回的商品真实字段）
const basicRows: { label: string; getValue: (p: Product) => string }[] = [
  { label: '价格', getValue: (p) => `¥${p.price}` },
  { label: '原价', getValue: (p) => `¥${p.originalPrice}` },
  { label: '折扣', getValue: (p) => `${Math.round((1 - p.price / p.originalPrice) * 100)}% OFF` },
  { label: '评分', getValue: (p) => `${p.rating} 分` },
  { label: '评价数', getValue: (p) => p.reviewCount.toLocaleString() },
  { label: '销量', getValue: (p) => `${(p.salesCount / 10000).toFixed(1)}万+` },
  { label: '品牌', getValue: (p) => p.brand },
  { label: '店铺', getValue: (p) => p.shop },
];

/* ============================================================
 * AI 对比：POST /api/products（后端按商品真实字段计算五维得分与推荐结论）
 * 不再本地自算，也不使用随机数
 * ============================================================ */
const comparison = ref<ComparisonResult | null>(null);
const comparing = ref(false);
const compareError = ref<string | null>(null);

const loadComparison = async (ids: string[]) => {
  if (ids.length < 2) {
    comparison.value = null;
    compareError.value = null;
    return;
  }
  comparing.value = true;
  compareError.value = null;
  try {
    comparison.value = await productService.compareProducts(ids);
  } catch (err) {
    comparison.value = null;
    compareError.value = err instanceof Error ? err.message : '商品对比失败';
  } finally {
    comparing.value = false;
  }
};

watch(selected, (ids) => loadComparison([...ids]), { immediate: false });

// 某维度下各商品得分（后端 scores 结构：scores[productId][dimension]）
const dimensionValues = (dimension: string) =>
  selectedProducts.value.map((p, i) => ({
    name: p.name.slice(0, 8),
    value: comparison.value?.scores?.[p.id]?.[dimension] ?? 0,
    color: colors[i],
  }));

const scoreDimensions = computed(() => comparison.value?.dimensions ?? []);
const recommendation = computed(() => comparison.value?.recommendation ?? '');
</script>

<template>
  <div class="p-6 lg:p-8">
    <!-- Header -->
    <div class="mb-6 flex items-center gap-3">
      <div
        class="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#8B5CF6] to-[#A78BFA]"
      >
        <GitCompare class="h-5 w-5 text-white" />
      </div>
      <div>
        <h1 class="text-xl font-bold text-white">多商品参数比对</h1>
        <p class="text-sm text-zinc-500">选择 2-4 件商品，AI 智能对比各维度参数</p>
      </div>
    </div>

    <DataState :loading="loading" :error="error" loading-text="正在加载商品列表…">
      <!-- Product Selection -->
      <div class="mb-6 rounded-xl border border-white/[0.06] bg-[#141420] p-5">
        <h3 class="mb-3 text-sm font-medium text-white">选择对比商品（最多4件）</h3>
        <div
          v-if="products.length === 0"
          class="py-6 text-center text-xs text-zinc-500"
        >
          暂无可对比商品
        </div>
        <div v-else class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <button
            v-for="p in products"
            :key="p.id"
            :class="
              cn(
                'relative flex flex-col items-center gap-2 rounded-xl border p-3 transition-all',
                selected.includes(p.id)
                  ? 'border-[#4F46E5]/40 bg-[#4F46E5]/5'
                  : 'border-white/[0.06] bg-white/[0.02] hover:border-white/[0.12]'
              )
            "
            @click="toggleProduct(p.id)"
          >
            <div
              v-if="selected.includes(p.id)"
              class="absolute -right-1 -top-1 flex h-5 w-5 items-center justify-center rounded-full bg-[#4F46E5]"
            >
              <Check class="h-3 w-3 text-white" />
            </div>
            <img :src="p.image" alt="" class="h-12 w-12 rounded-lg object-cover" />
            <p class="text-[10px] text-zinc-400 text-center truncate w-full">{{ p.name }}</p>
            <p class="text-xs font-bold text-[#4F46E5]">¥{{ p.price }}</p>
          </button>
        </div>
      </div>

      <div
        v-if="selectedProducts.length < 2"
        class="flex flex-col items-center justify-center rounded-xl border border-white/[0.06] bg-[#141420] py-20"
      >
        <GitCompare class="h-12 w-12 text-zinc-700 mb-4" />
        <p class="text-sm text-zinc-500">请至少选择 2 件商品进行对比</p>
      </div>

      <template v-else>
        <!-- Basic Info Comparison -->
        <div class="mb-6 rounded-xl border border-white/[0.06] bg-[#141420] overflow-hidden">
          <div class="border-b border-white/[0.06] px-5 py-3">
            <h3 class="text-sm font-medium text-white">基本信息对比</h3>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full">
              <thead>
                <tr class="border-b border-white/[0.04]">
                  <th class="px-5 py-3 text-left text-xs font-medium text-zinc-500 w-32">维度</th>
                  <th
                    v-for="(p, i) in selectedProducts"
                    :key="p.id"
                    class="px-5 py-3 text-left text-xs font-medium"
                    :style="{ color: colors[i] }"
                  >
                    {{ p.name.slice(0, 12) }}...
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in basicRows" :key="row.label" class="border-b border-white/[0.02]">
                  <td class="px-5 py-2.5 text-xs text-zinc-500">{{ row.label }}</td>
                  <td
                    v-for="p in selectedProducts"
                    :key="p.id"
                    class="px-5 py-2.5 text-sm text-white"
                  >
                    {{ row.getValue(p) }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- Specs Comparison -->
        <div class="mb-6 rounded-xl border border-white/[0.06] bg-[#141420] overflow-hidden">
          <div class="border-b border-white/[0.06] px-5 py-3">
            <h3 class="text-sm font-medium text-white">规格参数对比</h3>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full">
              <thead>
                <tr class="border-b border-white/[0.04]">
                  <th class="px-5 py-3 text-left text-xs font-medium text-zinc-500 w-32">参数</th>
                  <th
                    v-for="(p, i) in selectedProducts"
                    :key="p.id"
                    class="px-5 py-3 text-left text-xs font-medium"
                    :style="{ color: colors[i] }"
                  >
                    {{ p.name.slice(0, 12) }}...
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="key in allSpecKeys" :key="key" class="border-b border-white/[0.02]">
                  <td class="px-5 py-2.5 text-xs text-zinc-500">{{ key }}</td>
                  <td
                    v-for="p in selectedProducts"
                    :key="p.id"
                    class="px-5 py-2.5 text-sm text-white"
                  >
                    <template v-if="p.specs[key]">{{ p.specs[key] }}</template>
                    <Minus v-else class="h-3 w-3 text-zinc-700" />
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- AI Score Comparison（后端真实得分） -->
        <div class="mb-6 rounded-xl border border-white/[0.06] bg-[#141420] p-5">
          <h3 class="mb-5 flex items-center gap-2 text-sm font-medium text-white">
            <Trophy class="h-4 w-4 text-[#4F46E5]" />
            AI 综合评分对比
          </h3>

          <div
            v-if="comparing"
            class="flex items-center justify-center gap-2 py-10 text-sm text-zinc-500"
          >
            <Loader2 class="h-4 w-4 animate-spin text-[#4F46E5]" />
            正在请求后端计算评分…
          </div>

          <div
            v-else-if="compareError"
            class="rounded-lg border border-red-500/25 bg-red-500/5 px-4 py-3 text-xs text-red-400"
          >
            {{ compareError }}
          </div>

          <template v-else>
            <div class="space-y-4">
              <ComparisonBar
                v-for="dimension in scoreDimensions"
                :key="dimension"
                :label="dimension"
                :values="dimensionValues(dimension)"
                :max-val="100"
              />
            </div>

            <!-- AI Recommendation（后端结论） -->
            <div
              v-if="recommendation"
              class="mt-6 rounded-lg border border-[#4F46E5]/20 bg-[#4F46E5]/5 p-4"
            >
              <div class="flex items-start gap-3">
                <div
                  class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#4F46E5]/20"
                >
                  <Trophy class="h-4 w-4 text-[#4F46E5]" />
                </div>
                <div>
                  <p class="text-sm font-medium text-white">AI 推荐结论</p>
                  <p class="mt-1 text-xs text-zinc-400 leading-relaxed">{{ recommendation }}</p>
                </div>
              </div>
            </div>
          </template>
        </div>
      </template>
    </DataState>
  </div>
</template>