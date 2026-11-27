# 前端数据来源盘点清单（改造前 → 改造后）

> 目标：前端所有页面展示的数据均来自后端真实接口，服务层不再存在 mock 降级路径。
> 盘点范围：`frontend/src`（9 个视图 / 15 个组件 / 服务层 / 类型 / 本地静态数据）与 `backend/app`。

## 一、数据来源总览

| 视图 | 当前数据来源 | 后端接口 | 判定 |
| --- | --- | --- | --- |
| `views/HomeView.vue` | 统计来自接口，涨幅与「最近动态」硬编码 | `GET /api/dashboard/stats` | 部分匹配 → 需改造 |
| `views/ad-center/DashboardView.vue` | **全部硬编码**（未 import 任何 service） | `GET /api/dashboard/stats` | 不匹配 → 需改造 |
| `views/ad-center/AdCenterView.vue` | 接口 | `GET /api/agents`、`GET /api/campaigns` | 匹配 → 补三态 |
| `views/ad-center/AgentsView.vue` | 接口（拓扑失败降级 mock） | `GET /api/agents`、`GET /api/agents/graph`、`POST /api/agents/run` | 匹配 → 去降级 |
| `views/shopping-assistant/ChatView.vue` | 接口 SSE | `POST /api/chat?stream=1` | 匹配 → 补错误态 |
| `views/shopping-assistant/CompareView.vue` | 本地自算 + `Math.random()`，未调对比接口 | `POST /api/products`（对比） | 不匹配 → 需改造 |
| `views/shopping-assistant/PriceAlertView.vue` | 接口 | `GET|POST /api/price-alerts` | 匹配 → 补三态 |
| `views/shopping-assistant/ReviewAnalysisView.vue` | 接口 + 硬编码 78%/12% | `GET /api/reviews?productId=` | 部分匹配 → 需改造 |
| `views/AutoPromoteView.vue` | 接口 + 本地假进度动画 + 硬编码降级文案 | `POST /api/promote`、`GET /api/promote` | 部分匹配 → 需改造 |

## 二、服务层（`lib/services/api.ts`）mock 回退点

`lib/mock/data.ts`（526 行）**仅被 `api.ts` 引用**，视图层无直接引用。服务层回退点共 16 处：

| 位置 | 方法 | mock 变量 |
| --- | --- | --- |
| `api.ts:37` | 全局 `USE_MOCK` 开关 | — |
| 70 / 79 / 88 | `productService.getProducts / getProductById / compareProducts` | `mockProducts` |
| 122 / 133 | `reviewService.getReviews / analyzeReviews` | `mockReviews` + 硬编码分析 |
| 153 / 161 | `priceAlertService.getAlerts / createAlert` | `mockPriceAlerts` / `mockProducts` |
| 220 / 254 | `chatService.sendMessage / sendMessageStream` | 硬编码话术 |
| 311 / 318 / 325 / 353 / 359 | `agentService` 5 个方法 | `mockAgents` / `mockOrchestrationGraph` |
| 389 / 397 | `campaignService` | `mockCampaigns` |
| 408 / 419 | `promoteService` | `mockPromoteTasks` |
| 430 | `dashboardService.getStats` | `mockDashboardStats` |

**改造后**：`USE_MOCK`、`delay()`、全部 mock import 与回退分支删除；`request<T>()` 抛错交由页面处理；`lib/mock/data.ts` 成为死文件并删除。

## 三、逐视图数据点映射（改造前 → 后端字段）

### 1. `DashboardView.vue`（硬编码，缺口最大）

| 数据点 | 改造前 | 后端现状 | 缺口与处置 |
| --- | --- | --- | --- |
| `gmvTrend`（12 点） | 硬编码 | 无时间序列 | 新增 `metrics` 日指标表 + 聚合 `gmvTrend` |
| `ctrTrend`（12 点） | 硬编码 | 无 | 同上，聚合 `ctrTrend` |
| `dailyGMV`（7 点）+ `dayLabels` | 硬编码 | 无 | 同上，取最近 7 日 |
| `keyMetrics`（4 项 + change） | 硬编码 | 无 | 聚合 `keyMetrics`（含 `change`/`trend`） |
| `funnelSteps`（4 级） | 硬编码 | 无（无加购量） | 日指标表含 `addToCart`，聚合 `funnel` |
| `ageDistribution`（4 档） | 硬编码 | `targetAudience.ageRange` 仅区间 | `targetAudience` 增 `ageBreakdown`，按触达加权聚合 |
| 性别分布 58%/42% | 硬编码 | `targetAudience.gender` 仅 all/female | `targetAudience` 增 `genderRatio`，聚合 |
| `interests` TOP5 | 硬编码 | `targetAudience.interests` 真实 | 按 `estimatedReach` 加权取 TOP5 |

### 2. `HomeView.vue`

| 数据点 | 改造前 | 后端现状 | 处置 |
| --- | --- | --- | --- |
| 6 个统计值 | 接口真实 | `/api/dashboard/stats` | 保持 |
| 6 个 `change` 涨幅 | 硬编码 | 无 | 由日指标表「最新日 vs 前一日」计算 `deltas` |
| `activities`（5 条） | 硬编码 | `Agent.logs` 真实 | 聚合各 Agent 最新日志为 `activities` |
| 接口失败 | 白屏无提示 | — | 补 loading / error 态 |

### 3. `CompareView.vue`

| 数据点 | 改造前 | 后端现状 | 处置 |
| --- | --- | --- | --- |
| 基本信息 / 规格对比表 | 由真实商品字段派生 | `GET /api/products` | 保持 |
| 五维评分（含 `售后 = 70 + Math.random()*25`） | 前端自算 + 随机 | `POST /api/products` 已返回 `scores` | 改为调用对比接口取 `scores` |
| AI 推荐结论 | 前端拼接 | 后端硬编码文案 | 后端改为按维度总分生成，前端直接展示 |

### 4. `ReviewAnalysisView.vue`

| 数据点 | 改造前 | 后端现状 | 处置 |
| --- | --- | --- | --- |
| 情感分布 / 关键词 | 接口真实 | `GET /api/reviews`（含 LLM 路径） | 保持 |
| 「好评提及率 78%」「差评提及率 12%」 | 硬编码 | `analysis.positive/negative` 真实 | 改用 `analysisData.positive/negative` |
| 无 Key 时降级 `ANALYSIS` 常量 | — | 硬编码 78/12 | 改为由库内评价的 `sentiment` 统计得出 |

### 5. `AutoPromoteView.vue`

| 数据点 | 改造前 | 后端现状 | 处置 |
| --- | --- | --- | --- |
| 任务与步骤 | 接口创建 | `POST /api/promote` | 保持 |
| 步骤进度 | 本地 `setTimeout` 假动画 | 后端不推进，步骤停留 pending | 后端用 Harness 工具链同步完成 5 步并回填真实结论 |
| 步骤结论 | 前端硬编码降级文案（"识别到 3 个核心卖点…"） | 无 Key 时为空 | 后端按商品真实数据生成；前端只渲染返回值 |
| 完成摘要「覆盖 250 万 / ROI 4.0+」 | 硬编码 | — | 由后端返回的步骤结论承载，前端不再自造 |

### 6. 其余视图（`AdCenterView` / `AgentsView` / `ChatView` / `PriceAlertView`）

| 视图 | 数据点 | 判定 | 处置 |
| --- | --- | --- | --- |
| `AdCenterView` | Agent 列表、投放计划 | 接口真实 | 补 loading / empty / error |
| `AgentsView` | Agent 列表、拓扑、编排结果 | 接口真实，拓扑/编排失败降级 mock | 去降级、补错误提示 |
| `ChatView` | SSE 流式对话 | 接口真实 | 已有错误态，改为展示后端错误文案 |
| `PriceAlertView` | 提醒列表、创建提醒 | 接口真实 | 补 loading / empty / error |

## 四、后端「伪造数据源」去伪清单

| 文件 | 伪造点 | 处置 |
| --- | --- | --- |
| `main.py` `/api/dashboard/stats` | 6 个写死标量 | 改为从 `Campaign` + 新增日指标表真实聚合 |
| `routers/products.py` | `售后 = 70 + random()*25`、写死 recommendation | 售后改为由真实字段确定性计算；recommendation 按总分生成 |
| `routers/reviews.py` | 降级 `ANALYSIS` 常量（78/12） | 改为按库内评价 `sentiment` 统计 |
| `services/chat_core.py` | `FALLBACK_RESPONSES` 写死商品名与价格 | 改为基于库内真实商品动态生成 |
| `routers/promote.py` | 无 Key 时步骤无结论 | 用 Harness 工具链真实计算每步结论 |
| `seed.py` | 无日指标、无受众细分 | 补 `daily metrics` 与 `targetAudience` 细分字段（存储在库，供聚合） |

## 五、改造后接口契约

统一保持 `{ success: boolean, data?: any, error?: string }`；接口不可用时服务层抛错，页面展示明确错误提示，**不再伪造或降级返回数据**。