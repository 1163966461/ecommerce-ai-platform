# 快手电商AI平台 - 产品需求说明书 (PRD)

## 1. 项目概述

### 1.1 项目背景
快手电商AI智能商业平台，旨在通过AI技术赋能电商全链路，为商家和消费者提供智能化的购物、投放、推广服务。

### 1.2 项目目标
- 提升消费者购物体验：通过AI对话式选购、评价分析、降价提醒等功能
- 提升商家投放效率：通过四大Agent协同的智能广告投放系统
- 降低投放门槛：一键推广，全流程自动化

### 1.3 技术栈
| 层级 | 技术选型 |
|------|----------|
| 前端框架 | Vue 3 + Vite |
| 前端路由 | Vue Router 4 |
| 开发语言 | TypeScript 5 |
| 样式方案 | Tailwind CSS v4 |
| UI 组件 | 手写局部组件 + lucide-vue-next 图标 |
| 后端框架 | FastAPI (Python 3.10+) |
| 数据访问 | SQLAlchemy 2.0 + PyMySQL (MySQL 5.7+ / 8.0) |
| Agent 编排 | LangGraph 状态图 + Harness 脚手架（supervisor 模式） |
| 能力模块 | prompt 版本化注册表 / skill 技能库 / MCP 工具协议（软探测接入） |
| 大语言模型 | 质谱大模型 (Mass Spectrum Model) |
| 向量数据库 | Milvus |

### 1.4 整体架构
```
┌─────────────────────────────────────────────────────┐
│                    前端展示层                         │
│  ┌──────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ AI购物助手 │  │ 磁力金牛AI投放 │  │  AI一键推广   │  │
│  └──────────┘  └──────────────┘  └──────────────┘  │
├─────────────────────────────────────────────────────┤
│                    API服务层                         │
│  /api/products  /api/chat  /api/agents  /api/...   │
├─────────────────────────────────────────────────────┤
│               Agent编排层（LangGraph Harness）        │
│  supervisor 状态图：兴趣推理→创意→选品→出价（条件路由）│
│  prompt 模块 / skill 模块 / MCP 工具（软探测，可降级） │
├─────────────────────────────────────────────────────┤
│                    AI能力层                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────┐  │
│  │质谱大模型  │  │  Milvus  │  │  业务逻辑服务     │  │
│  └──────────┘  └──────────┘  └──────────────────┘  │
└─────────────────────────────────────────────────────┘
```

---

## 2. 功能模块

### 2.1 模块一：AI购物助手

#### 2.1.1 智能对话选购
- **功能描述**：用户通过自然语言与AI助手对话，获取商品推荐、选购建议
- **核心能力**：
  - 理解用户购物意图，推荐匹配商品
  - 支持多轮对话，逐步细化需求
  - 商品推荐卡片展示（图片、价格、评分、折扣）
  - 快捷问题引导
- **交互流程**：
  1. 用户输入需求（文字/快捷问题）
  2. AI解析意图，匹配商品库
  3. 返回推荐结果 + 商品卡片
  4. 用户可继续追问或查看详情

#### 2.1.2 降价提醒
- **功能描述**：用户设置目标价格，当商品价格降至目标价时通知用户
- **核心能力**：
  - 商品历史价格趋势图展示
  - 自定义目标价格设置
  - 提醒状态管理（监控中/已触发/已过期）
  - 降价幅度百分比展示
- **数据字段**：
  | 字段 | 类型 | 说明 |
  |------|------|------|
  | id | string | 提醒ID |
  | productId | string | 商品ID |
  | currentPrice | number | 当前价格 |
  | targetPrice | number | 目标价格 |
  | lowestPrice | number | 历史最低价 |
  | historyPrices | array | 价格历史 |
  | status | enum | active/triggered/expired |

#### 2.1.3 好评差评拆解
- **功能描述**：AI自动分析商品评价，提取好评/差评关键词，多维度评分
- **核心能力**：
  - 情感分布可视化（好评/中评/差评占比）
  - 好评关键词提取与展示
  - 差评关键词提取与展示
  - 评价维度评分（音质、降噪、舒适度等）
  - 单条评价的AI拆解详情
- **分析维度**：
  - 整体情感分布百分比
  - TOP好评关键词（5个）
  - TOP差评关键词（4个）
  - 各维度评分条（0-100分）

#### 2.1.4 多商品参数比对
- **功能描述**：选择2-4件商品，AI智能对比各维度参数
- **核心能力**：
  - 商品多选（最多4件）
  - 基本信息对比表格（价格、评分、销量等）
  - 规格参数对比表格
  - AI综合评分对比（性价比/品质/口碑/销量/售后）
  - AI推荐结论生成
- **对比维度**：
  | 维度 | 计算方式 |
  |------|----------|
  | 性价比 | 原价/现价 * 50 |
  | 品质 | 评分 * 20 |
  | 口碑 | 评价数 / 1000 * 7 |
  | 销量 | 销量 / 10000 * 10 |
  | 售后 | 综合评估 |

---

### 2.2 模块二：磁力金牛AI投放中枢

#### 2.2.1 投放中枢主页
- **功能描述**：展示四大Agent协同架构和投放计划概览
- **核心能力**：
  - Agent协同架构可视化（节点 + 数据流连线）
  - Agent状态实时监控（运行中/待命/已完成/异常）
  - 投放计划列表（状态、预算、核心指标）
  - 关键指标展示（曝光、点击率、转化、ROI）

#### 2.2.2 四大Agent协同架构

##### 用户兴趣推理Agent
- **职责**：基于用户行为数据和画像，推理目标受众的兴趣偏好与消费意图
- **核心指标**：
  | 指标 | 说明 |
  |------|------|
  | 分析用户数 | 已分析的用户总量 |
  | 兴趣标签 | 生成的兴趣标签数 |
  | 推理准确率 | 兴趣预测准确度 |
  | 响应时间 | 单次推理耗时 |

##### 创意Agent
- **职责**：自动生成广告创意素材，包括标题、文案、封面图建议
- **核心指标**：
  | 指标 | 说明 |
  |------|------|
  | 生成创意数 | 累计生成的创意方案 |
  | 点击率提升 | 相比人工创意的CTR提升 |
  | 素材通过率 | 审核通过比例 |
  | 平均生成时间 | 单组创意生成耗时 |

##### 选品Agent
- **职责**：基于市场趋势和库存数据，智能推荐最优投放商品组合
- **核心指标**：
  | 指标 | 说明 |
  |------|------|
  | 推荐商品数 | 推荐的商品总数 |
  | 爆品命中率 | 推荐商品成为爆品的概率 |
  | 库存匹配率 | 推荐商品库存充足率 |
  | 品类覆盖 | 覆盖的品类数量 |

##### 出价决策Agent
- **职责**：实时竞价决策，动态调整出价策略以最大化ROI
- **核心指标**：
  | 指标 | 说明 |
  |------|------|
  | 决策次数/分 | 每分钟出价决策次数 |
  | 平均ROI | 投放回报率 |
  | 预算利用率 | 预算消耗占比 |
  | 竞价胜率 | 竞价成功比例 |

#### 2.2.3 Agent管理
- **功能描述**：管理四大Agent的运行状态、查看详细日志和指标，并可视化 LangGraph 编排拓扑
- **核心能力**：
  - Agent列表（状态、描述）
  - Agent详情面板（指标卡片、运行日志，附该 Agent 在编排图中的节点信息）
  - Agent控制（启动/暂停/重启）
  - 运行日志实时展示（info/warn/error/success级别）
  - LangGraph 编排拓扑可视化（引擎状态、prompt/skill/MCP 模块探测结果、节点与条件派发、
    执行模式、一键执行编排并展示 runId / 各节点产出 / 时间线）
  - 接口不可用时降级为内置静态拓扑，页面提示「后端未连接」

- **编排实现**：四大 Agent 由 `backend/app/harness/` 的 LangGraph 状态图编排，采用 supervisor
  模式（调度器条件派发 + 各节点回环），支持 `full/audience/creative/selection/bidding` 执行模式、
  `skip` 与 `maxSteps` 护栏，以及 ROI 不达标时重跑创意与出价的优化回路。详见 `docs/HARNESS.md`。

#### 2.2.4 数据看板
- **功能描述**：投放数据的实时监控与分析
- **核心能力**：
  - 关键指标卡片（曝光/点击率/GMV/ROI + 趋势图）
  - 每日GMV柱状图
  - 转化漏斗（曝光→点击→加购→下单）
  - 受众画像（年龄分布/性别分布/兴趣标签）

---

### 2.3 模块三：AI一键推广

#### 2.3.1 一键推广
- **功能描述**：全流程自动化投放，从选品到上线一键完成
- **执行流程**：
  | 步骤 | 名称 | 描述 | 预计耗时 |
  |------|------|------|----------|
  | 1 | 商品分析 | AI分析商品特征、卖点与目标人群 | 2-3s |
  | 2 | 受众定位 | 推理最佳目标受众画像 | 1-2s |
  | 3 | 创意生成 | 自动生成广告标题与素材 | 4-5s |
  | 4 | 出价策略 | 制定最优出价与预算分配 | 1-2s |
  | 5 | 投放启动 | 一键启动广告投放 | <1s |

- **核心能力**：
  - 商品选择（从商品库选取）
  - 预算设置（快捷金额 + 自定义）
  - 执行流程可视化（步骤状态实时更新）
  - 执行结果展示（每步输出 + 完成总结）
  - 状态流转：idle → analyzing → planning → executing → completed

---

## 3. 页面路由规划

| 路由 | 页面 | 说明 |
|------|------|------|
| `/` | 首页 | 平台概览 + 三大模块入口 + 数据统计 |
| `/shopping-assistant` | AI购物助手 | 智能对话选购 |
| `/shopping-assistant/price-alert` | 降价提醒 | 价格监控与提醒 |
| `/shopping-assistant/review-analysis` | 评价拆解 | AI评价分析 |
| `/shopping-assistant/compare` | 参数比对 | 多商品对比 |
| `/ad-center` | 投放中枢 | Agent协同 + 投放计划 |
| `/ad-center/agents` | Agent管理 | Agent详情与控制 |
| `/ad-center/dashboard` | 数据看板 | 投放数据分析 |
| `/auto-promote` | 一键推广 | 全流程自动化投放 |

---

## 4. API接口定义

### 4.1 商品接口 `/api/products`

**GET** - 获取商品列表
```
Query: category?: string, id?: string
Response: { success: true, data: Product[] }
```

**POST** - 商品对比
```
Body: { ids: string[] }
Response: { success: true, data: ComparisonResult }
```

### 4.2 AI对话接口 `/api/chat`

**POST** - 发送对话消息
```
Body: { message: string }
Response: { success: true, data: ChatMessage }
```

### 4.3 评价接口 `/api/reviews`

**GET** - 获取评价及分析
```
Query: productId: string
Response: { success: true, data: { reviews: Review[], analysis: ReviewAnalysis } }
```

### 4.4 降价提醒接口 `/api/price-alerts`

**GET** - 获取提醒列表
```
Response: { success: true, data: PriceAlert[] }
```

**POST** - 创建提醒
```
Body: { productId: string, targetPrice: number }
Response: { success: true, data: PriceAlert }
```

### 4.5 Agent接口 `/api/agents`

**GET** - 获取Agent列表
```
Response: { success: true, data: Agent[] }
```

**POST** - 控制Agent
```
Body: { agentId: string, action: 'start' | 'stop' | 'run' }
Response: { success: true, data: { agentId, action, message, orchestration? } }
# action='run' 时附带 LangGraph 编排结果
```

**GET** `/api/agents/graph` - 获取编排图拓扑（节点 / 边 / 执行模式 / 工具 / MCP / 能力探测）
```
Response: { success: true, data: { engine, engineAvailable, engineVersion, pattern,
                                    entry, end, executionOrder, defaultMode, modes,
                                    maxSteps, nodes, edges, capabilities, tools, mcp } }
```

**POST** `/api/agents/run` - 执行一次编排
```
Body: { productId?, budget?, goal?, mode?, agents?, skip?, maxSteps?, optimize?, targetRoi? }
Response: { success: true, data: { runId, status, engine, mode, completed, skipped, steps,
                                   passes, latencyMs, agents, outputs, timeline, trace, summary } }
```

**GET** `/api/system/*` - 能力与资源只读接口
```
GET /api/system/capabilities  → { capabilities: { prompts, skills, mcp }, prompts, skills, mcp }
GET /api/system/prompts       → { stats, templates }（支持 ?module= 过滤）
GET /api/system/tools         → { count, tools }
GET /api/system/skills        → { stats, skills, agentMapping }
```

### 4.6 投放计划接口 `/api/campaigns`

**GET** - 获取投放计划
```
Query: id?: string
Response: { success: true, data: CampaignPlan[] }
```

### 4.7 一键推广接口 `/api/promote`

**POST** - 创建推广任务
```
Body: { productId: string, budget: number }
Response: { success: true, data: PromoteTask }
```

**GET** - 获取任务状态
```
Query: taskId?: string
Response: { success: true, data: PromoteTask[] }
```

---

## 5. 核心数据结构

### 5.1 商品 (Product)
```typescript
interface Product {
  id: string;
  name: string;
  image: string;
  price: number;
  originalPrice: number;
  category: string;
  brand: string;
  rating: number;
  reviewCount: number;
  salesCount: number;
  specs: Record<string, string>;
  tags: string[];
  shop: string;
}
```

### 5.2 评价 (Review)
```typescript
interface Review {
  id: string;
  productId: string;
  userName: string;
  avatar: string;
  rating: number;
  content: string;
  images: string[];
  createdAt: string;
  sentiment: 'positive' | 'negative' | 'neutral';
  aspects: ReviewAspect[];
}
```

### 5.3 Agent
```typescript
interface Agent {
  id: string;
  name: string;
  type: 'interest' | 'creative' | 'product' | 'bidding';
  status: 'idle' | 'running' | 'completed' | 'error';
  description: string;
  metrics: AgentMetric[];
  logs: AgentLog[];
}
```

### 5.4 投放计划 (CampaignPlan)
```typescript
interface CampaignPlan {
  id: string;
  name: string;
  status: 'draft' | 'running' | 'paused' | 'completed';
  budget: number;
  spent: number;
  startDate: string;
  endDate: string;
  targetAudience: TargetAudience;
  products: Product[];
  metrics: CampaignMetrics;
  agentResults: AgentResult[];
}
```

### 5.5 推广任务 (PromoteTask)
```typescript
interface PromoteTask {
  id: string;
  status: 'idle' | 'analyzing' | 'planning' | 'executing' | 'completed' | 'failed';
  currentStep: number;
  totalSteps: number;
  steps: PromoteStep[];
  result?: CampaignPlan;
  createdAt: string;
}
```

---

## 6. 非功能性需求

### 6.1 性能要求
- 页面首屏加载 < 2s
- API响应时间 < 500ms
- AI对话响应 < 3s

### 6.2 设计规范
- 暗色主题，主色快手橙 #FF4906
- 卡片圆角 12px，按钮圆角 8px
- 过渡动画 150ms/300ms
- 详见 DESIGN.md

### 6.3 兼容性
- 支持 Chrome 90+、Safari 15+、Firefox 90+
- 响应式布局（移动端/平板/桌面端）

### 6.4 安全要求
- API接口统一返回格式 `{ success, data?, error? }`
- 敏感数据不暴露到前端
- 用户输入做校验和过滤
