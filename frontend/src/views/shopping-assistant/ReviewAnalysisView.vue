<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { BarChart3, Star, ThumbsDown, ThumbsUp } from 'lucide-vue-next';
import { cn } from '@/lib/utils';
import { productService, reviewService, type ReviewAnalysis } from '@/lib/services/api';
import type { Product, Review } from '@/lib/types';
import SentimentBar from '@/components/shopping-assistant/SentimentBar.vue';
import ReviewCard from '@/components/shopping-assistant/ReviewCard.vue';
import DataState from '@/components/common/DataState.vue';

const products = ref<Product[]>([]);
const selectedProduct = ref('');
const reviews = ref<Review[]>([]);
const analysis = ref<ReviewAnalysis | null>(null);

// 商品列表三态
const loading = ref(true);
const error = ref<string | null>(null);

// 评价与分析的三态（切换商品时刷新）
const detailLoading = ref(false);
const detailError = ref<string | null>(null);

// 加载商品列表，默认选中第一个
const loadProducts = async () => {
  loading.value = true;
  error.value = null;
  try {
    const list = await productService.getProducts();
    products.value = list;
    selectedProduct.value = list[0]?.id || '';
  } catch (err) {
    products.value = [];
    error.value = err instanceof Error ? err.message : '商品列表加载失败';
  } finally {
    loading.value = false;
  }
};

onMounted(loadProducts);

// 切换商品时重新拉取评价与 AI 分析（一次请求同时取回 reviews 与 analysis）
watch(selectedProduct, async (productId) => {
  if (!productId) return;
  detailLoading.value = true;
  detailError.value = null;
  try {
    const detail = await reviewService.getReviewDetail(productId);
    reviews.value = detail.reviews;
    analysis.value = detail.analysis;
  } catch (err) {
    reviews.value = [];
    analysis.value = null;
    detailError.value = err instanceof Error ? err.message : '评价分析加载失败';
  } finally {
    detailLoading.value = false;
  }
});

const product = computed(() => products.value.find((p) => p.id === selectedProduct.value));

// 情感分布（后端真实统计，无数据时为 0）
const analysisData = computed<ReviewAnalysis>(
  () =>
    analysis.value ?? {
      positive: 0,
      negative: 0,
      neutral: 0,
      topPositive: [],
      topNegative: [],
    }
);
</script>

<template>
  <div class="p-6 lg:p-8">
    <!-- Header -->
    <div class="mb-6 flex items-center gap-3">
      <div
        class="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#3B82F6] to-[#60A5FA]"
      >
        <Star class="h-5 w-5 text-white" />
      </div>
      <div>
        <h1 class="text-xl font-bold text-white">评价 AI 拆解</h1>
        <p class="text-sm text-zinc-500">AI 自动分析好评/差评，提取关键维度</p>
      </div>
    </div>

    <DataState :loading="loading" :error="error" loading-text="正在加载商品列表…">
      <!-- Product Selector -->
      <div class="mb-6 flex gap-3 overflow-x-auto pb-2">
        <button
          v-for="p in products.slice(0, 4)"
          :key="p.id"
          :class="
            cn(
              'flex shrink-0 items-center gap-2 rounded-xl border px-4 py-2.5 text-sm transition-all',
              selectedProduct === p.id
                ? 'border-[#FF4906]/30 bg-[#FF4906]/5 text-white'
                : 'border-white/[0.06] bg-[#141420] text-zinc-400 hover:border-white/[0.12]'
            )
          "
          @click="selectedProduct = p.id"
        >
          <img :src="p.image" alt="" class="h-6 w-6 rounded object-cover" />
          <span class="truncate max-w-[120px]">{{ p.name }}</span>
        </button>
      </div>

      <!-- 评价与分析的三态：接口失败只提示，不展示伪造占比 -->
      <div
        v-if="detailLoading"
        class="flex flex-col items-center justify-center rounded-xl border border-white/[0.06] bg-[#141420] py-20"
      >
        <span class="h-8 w-8 animate-spin rounded-full border-2 border-[#FF4906]/30 border-t-[#FF4906]" />
        <p class="mt-4 text-sm text-zinc-500">正在加载评价与 AI 分析…</p>
      </div>

      <div
        v-else-if="detailError"
        class="flex flex-col items-center justify-center rounded-xl border border-red-500/25 bg-red-500/5 py-20"
      >
        <p class="text-sm text-red-400">{{ detailError }}</p>
        <p class="mt-1 text-xs text-zinc-500">
          请确认后端服务已启动（默认 http://localhost:8000）
        </p>
      </div>

      <template v-else>
        <!-- Analysis Overview -->
        <div class="mb-6 grid grid-cols-1 gap-5 lg:grid-cols-3">
          <!-- Sentiment Distribution -->
          <div class="rounded-xl border border-white/[0.06] bg-[#141420] p-5">
            <h3 class="mb-4 flex items-center gap-2 text-sm font-medium text-white">
              <BarChart3 class="h-4 w-4 text-[#FF4906]" />
              情感分布
            </h3>
            <SentimentBar
              :positive="analysisData.positive"
              :negative="analysisData.negative"
              :neutral="analysisData.neutral"
            />
            <div class="mt-4 text-center">
              <p class="text-3xl font-bold text-white">{{ product?.rating }}</p>
              <div class="flex items-center justify-center gap-1 mt-1">
                <Star
                  v-for="n in 5"
                  :key="n"
                  :class="
                    cn(
                      'h-3.5 w-3.5',
                      n - 1 < Math.round(product?.rating || 0)
                        ? 'fill-yellow-400 text-yellow-400'
                        : 'text-zinc-700'
                    )
                  "
                />
              </div>
              <p class="mt-1 text-xs text-zinc-500">
                {{ product?.reviewCount?.toLocaleString() }} 条评价
              </p>
            </div>
          </div>

          <!-- Top Positive -->
          <div class="rounded-xl border border-white/[0.06] bg-[#141420] p-5">
            <h3 class="mb-4 flex items-center gap-2 text-sm font-medium text-white">
              <ThumbsUp class="h-4 w-4 text-emerald-400" />
              好评关键词
            </h3>
            <div v-if="analysisData.topPositive.length === 0" class="text-xs text-zinc-600">
              暂无好评关键词
            </div>
            <div v-else class="flex flex-wrap gap-2">
              <span
                v-for="tag in analysisData.topPositive"
                :key="tag"
                class="rounded-full bg-emerald-500/10 px-3 py-1.5 text-xs text-emerald-400"
              >
                {{ tag }}
              </span>
            </div>
            <div class="mt-4 space-y-2">
              <div class="flex items-center justify-between text-xs">
                <span class="text-zinc-500">好评提及率</span>
                <span class="text-emerald-400 font-medium">{{ analysisData.positive }}%</span>
              </div>
              <div class="h-1.5 rounded-full bg-white/[0.04]">
                <div
                  class="h-full rounded-full bg-emerald-500"
                  :style="{ width: analysisData.positive + '%' }"
                />
              </div>
            </div>
          </div>

          <!-- Top Negative -->
          <div class="rounded-xl border border-white/[0.06] bg-[#141420] p-5">
            <h3 class="mb-4 flex items-center gap-2 text-sm font-medium text-white">
              <ThumbsDown class="h-4 w-4 text-red-400" />
              差评关键词
            </h3>
            <div v-if="analysisData.topNegative.length === 0" class="text-xs text-zinc-600">
              暂无差评关键词
            </div>
            <div v-else class="flex flex-wrap gap-2">
              <span
                v-for="tag in analysisData.topNegative"
                :key="tag"
                class="rounded-full bg-red-500/10 px-3 py-1.5 text-xs text-red-400"
              >
                {{ tag }}
              </span>
            </div>
            <div class="mt-4 space-y-2">
              <div class="flex items-center justify-between text-xs">
                <span class="text-zinc-500">差评提及率</span>
                <span class="text-red-400 font-medium">{{ analysisData.negative }}%</span>
              </div>
              <div class="h-1.5 rounded-full bg-white/[0.04]">
                <div
                  class="h-full rounded-full bg-red-500"
                  :style="{ width: analysisData.negative + '%' }"
                />
              </div>
            </div>
          </div>
        </div>

        <!-- Reviews List -->
        <div>
          <h3 class="mb-4 text-sm font-medium text-white">评价详情（AI 拆解）</h3>
          <div v-if="reviews.length === 0" class="py-8 text-center text-sm text-zinc-500">
            该商品暂无评价数据
          </div>
          <div v-else class="space-y-4">
            <ReviewCard v-for="review in reviews" :key="review.id" :review="review" />
          </div>
        </div>
      </template>
    </DataState>
  </div>
</template>