// 商品类型
export interface Product {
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

// 评价类型
export interface Review {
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

export interface ReviewAspect {
  label: string;
  sentiment: 'positive' | 'negative' | 'neutral';
  score: number;
  detail: string;
}

// 降价提醒
export interface PriceAlert {
  id: string;
  productId: string;
  productName: string;
  productImage: string;
  currentPrice: number;
  targetPrice: number;
  lowestPrice: number;
  historyPrices: { date: string; price: number }[];
  status: 'active' | 'triggered' | 'expired';
  createdAt: string;
}

// 对话消息
export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  productRecommendations?: Product[];
  comparisonResult?: ComparisonResult;
}

// 商品对比
export interface ComparisonResult {
  products: Product[];
  dimensions: string[];
  scores: Record<string, Record<string, number>>;
  recommendation: string;
}

// Agent 类型
export interface Agent {
  id: string;
  name: string;
  type: AgentType;
  status: 'idle' | 'running' | 'completed' | 'error';
  description: string;
  icon: string;
  metrics: AgentMetric[];
  logs: AgentLog[];
}

export type AgentType = 'interest' | 'creative' | 'product' | 'bidding';

export interface AgentMetric {
  label: string;
  value: string | number;
  trend?: 'up' | 'down' | 'stable';
  change?: number;
}

export interface AgentLog {
  id: string;
  timestamp: string;
  level: 'info' | 'warn' | 'error' | 'success';
  message: string;
  data?: Record<string, unknown>;
}

// 投放计划
export interface CampaignPlan {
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

export interface TargetAudience {
  ageRange: [number, number];
  gender: 'all' | 'male' | 'female';
  regions: string[];
  interests: string[];
  estimatedReach: number;
}

export interface CampaignMetrics {
  impressions: number;
  clicks: number;
  ctr: number;
  conversions: number;
  cvr: number;
  roi: number;
  gmv: number;
}

export interface AgentResult {
  agentType: AgentType;
  status: 'pending' | 'running' | 'completed' | 'failed';
  output: Record<string, unknown>;
  confidence: number;
  executionTime: number;
}

// 一键推广任务
export interface PromoteTask {
  id: string;
  status: PromoteStatus;
  currentStep: number;
  totalSteps: number;
  steps: PromoteStep[];
  result?: CampaignPlan;
  createdAt: string;
}

export type PromoteStatus = 'idle' | 'analyzing' | 'planning' | 'executing' | 'completed' | 'failed';

export interface PromoteStep {
  id: number;
  name: string;
  description: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'skipped';
  result?: string;
  duration?: number;
}

// 首页统计 / 数据看板（均由 GET /api/dashboard/stats 真实聚合）
export interface DashboardStats {
  // 顶部概览标量
  totalGMV: number;
  totalOrders: number;
  activeCampaigns: number;
  avgROI: number;
  todayVisitors: number;
  conversionRate: number;
  // 统计区间描述
  rangeLabel: string;
  // 时间序列（后端日指标表聚合）
  gmvTrend: DashboardTrend;
  ctrTrend: DashboardTrend;
  dailyGMV: DashboardTrend;
  // 关键指标卡（含环比变化）
  keyMetrics: DashboardKeyMetric[];
  // 转化漏斗
  funnel: DashboardFunnelStep[];
  // 受众画像（由投放计划目标受众加权聚合）
  audience: DashboardAudience;
  // 最近动态（由 Agent 运行日志聚合）
  activities: DashboardActivity[];
  // 顶部 6 个统计值的环比
  deltas: Record<string, DashboardDelta>;
}

export interface DashboardTrend {
  labels: string[];
  values: number[];
}

export interface DashboardKeyMetric {
  key: string;
  label: string;
  value: string;
  change: string;
  trend: 'up' | 'down';
}

export interface DashboardFunnelStep {
  label: string;
  value: number;
  percent: number;
}

export interface DashboardAudience {
  age: { range: string; percent: number }[];
  gender: { male: number; female: number };
  interests: string[];
}

export interface DashboardActivity {
  time: string;
  text: string;
  type: 'success' | 'info' | 'warn' | 'error';
}

export interface DashboardDelta {
  change: string;
  trend: 'up' | 'down';
}

/* ============================================================
 * LangGraph 编排（后端 Harness 暴露的图拓扑与执行结果）
 * 接口：GET /api/agents/graph、POST /api/agents/run
 * ============================================================ */

// 编排图中的 Agent key（与后端 harness/registry.py 一致）
export type AgentKey = 'interest' | 'creative' | 'selection' | 'bidding';

// 图节点：supervisor 只有基础字段，Agent 节点额外带 key / skill / tools 等
export interface GraphNode {
  node: string;
  kind: 'supervisor' | 'agent' | string;
  name: string;
  description: string;
  role: string;
  key?: AgentKey;
  agent_id?: string;
  type?: AgentType;
  skill?: string;
  prompt?: string;
  tools?: string[];
  inputs?: string[];
  outputs?: string[];
  order?: number;
}

// 图边：entry（入口）/ conditional（条件派发）/ loop（回到调度器）
export interface GraphEdge {
  from: string;
  to: string;
  kind: 'entry' | 'conditional' | 'loop' | string;
  label?: string;
}

// 工具元数据（经 MCP 服务器暴露）
export interface ToolMeta {
  name: string;
  description: string;
  parameters: Record<string, unknown>;
  server: string;
}

export interface McpServerView {
  name: string;
  title?: string;
  version?: string;
  transport: string;
  description?: string;
  toolCount: number;
  available: boolean;
  reason?: string;
}

// MCP 拓扑段
export interface McpTopology {
  available: boolean;
  protocolVersion: string;
  servers: McpServerView[];
  tools: ToolMeta[];
  toolNode: { name: string; available: boolean; toolCount: number; error?: string };
  error?: string;
}

// 编排图拓扑（GET /api/agents/graph 的 data）
export interface OrchestrationGraph {
  engine: string;
  engineAvailable: boolean;
  engineVersion: string;
  engineError: string;
  pattern: string;
  entry: string;
  end: string;
  executionOrder: AgentKey[];
  defaultMode: string;
  modes: Record<string, AgentKey[]>;
  maxSteps: number;
  nodes: GraphNode[];
  edges: GraphEdge[];
  capabilities: { prompts: boolean; skills: boolean; mcp: boolean };
  tools: ToolMeta[];
  mcp: McpTopology;
}

// 单个 Agent 的编排产出
export interface OrchestrationAgentOutput {
  agent: AgentKey;
  agentId: string;
  node: string;
  title: string;
  summary: string;
  data: Record<string, any>;
  source: string;
  skill: string;
  tools: string[];
  latencyMs: number;
  passIndex: number;
}

// 编排时间线事件
export interface OrchestrationEvent {
  type: string;
  ts: string;
  [key: string]: any;
}

// 编排执行结果（POST /api/agents/run 的 data）
export interface OrchestrationResult {
  runId: string;
  status: string;
  engine: string;
  pattern: string;
  mode: string;
  goal: string;
  order: AgentKey[];
  completed: AgentKey[];
  skipped: AgentKey[];
  steps: number;
  passes: number;
  finished: boolean;
  llmUsed: boolean;
  latencyMs: number;
  agents: OrchestrationAgentOutput[];
  outputs: Record<string, any>;
  timeline: OrchestrationEvent[];
  errors: string[];
  capabilities: { prompts: boolean; skills: boolean; mcp: boolean };
  summary: string;
}

// 编排执行入参
export interface OrchestrationRunOptions {
  productId?: string;
  budget?: number;
  goal?: string;
  mode?: string;
  agents?: AgentKey[];
  skip?: AgentKey[];
  maxSteps?: number;
  optimize?: boolean;
  targetRoi?: number;
}
