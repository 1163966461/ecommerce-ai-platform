import type {
  Agent,
  CampaignPlan,
  ChatMessage,
  ComparisonResult,
  DashboardStats,
  OrchestrationGraph,
  OrchestrationResult,
  OrchestrationRunOptions,
  PriceAlert,
  Product,
  PromoteTask,
  Review,
} from '../types';

/* ============================================================
 * 前后端联调入口
 * ------------------------------------------------------------
 * 全部方法直接请求真实后端（FastAPI，端口 8000），响应格式统一为：
 *     { success: boolean, data?: any, error?: string }
 * 本文件通过 request<T>() 统一解包，业务层只拿到 data。
 *
 * 约定：
 *   1. 不存在任何本地 Mock 回退路径；后端不可用时抛出 Error，
 *      由页面捕获并展示明确的错误提示（不再伪造数据）。
 *   2. 环境变量 VITE_API_BASE 可覆盖后端地址，默认 http://localhost:8000。
 * ============================================================ */
const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000';

/** 后端连接失败时统一的提示文案 */
function offlineError(): Error {
  return new Error(`无法连接后端服务（${API_BASE}），请确认 FastAPI 服务已启动`);
}

/** 统一请求封装：发起请求 → 校验 HTTP 与 { success } → 返回 data，失败即抛错 */
async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...((options.headers as Record<string, string>) || {}),
      },
    });
  } catch {
    throw offlineError();
  }

  let json: { success?: boolean; data?: unknown; error?: string } | null = null;
  try {
    json = (await res.json()) as { success?: boolean; data?: unknown; error?: string };
  } catch {
    throw new Error(`后端返回了非 JSON 响应（HTTP ${res.status}）`);
  }

  if (!res.ok || !json?.success) {
    throw new Error(json?.error || `请求失败（HTTP ${res.status}）`);
  }
  return json.data as T;
}

/** 评价分析结果结构（后端 /api/reviews 返回） */
export interface ReviewAnalysis {
  positive: number;
  negative: number;
  neutral: number;
  topPositive: string[];
  topNegative: string[];
}

/** 评价与 AI 分析的组合返回（同一次请求，避免重复拉取） */
export interface ReviewDetail {
  reviews: Review[];
  analysis: ReviewAnalysis;
}

// 商品服务
export const productService = {
  async getProducts(category?: string): Promise<Product[]> {
    const query = category ? `?category=${encodeURIComponent(category)}` : '';
    return request<Product[]>('/api/products' + query);
  },

  async getProductById(id: string): Promise<Product> {
    return request<Product>(`/api/products?id=${encodeURIComponent(id)}`);
  },

  /** POST /api/products：由后端按商品真实字段计算各维度得分与推荐结论 */
  async compareProducts(ids: string[]): Promise<ComparisonResult> {
    return request<ComparisonResult>('/api/products', {
      method: 'POST',
      body: JSON.stringify({ ids }),
    });
  },
};

// 评价服务（后端返回 { reviews, analysis }）
export const reviewService = {
  /** 一次取回评价列表与 AI 分析结果（后端同一响应体） */
  async getReviewDetail(productId: string): Promise<ReviewDetail> {
    return request<ReviewDetail>(`/api/reviews?productId=${encodeURIComponent(productId)}`);
  },

  async getReviews(productId: string): Promise<Review[]> {
    const data = await request<ReviewDetail>(
      `/api/reviews?productId=${encodeURIComponent(productId)}`
    );
    return data.reviews;
  },

  async analyzeReviews(productId: string): Promise<ReviewAnalysis> {
    const data = await request<ReviewDetail>(
      `/api/reviews?productId=${encodeURIComponent(productId)}`
    );
    return data.analysis;
  },
};

// 降价提醒服务
export const priceAlertService = {
  async getAlerts(): Promise<PriceAlert[]> {
    return request<PriceAlert[]>('/api/price-alerts');
  },

  async createAlert(productId: string, targetPrice: number): Promise<PriceAlert> {
    return request<PriceAlert>('/api/price-alerts', {
      method: 'POST',
      body: JSON.stringify({ productId, targetPrice }),
    });
  },
};

/** 流式对话事件回调 */
export interface ChatStreamHandlers {
  onDelta: (text: string) => void;
  onProducts: (products: Product[]) => void;
  onDone: () => void;
  onError: (err: Error) => void;
}

// AI 对话服务
export const chatService = {
  async sendMessage(message: string): Promise<ChatMessage> {
    return request<ChatMessage>('/api/chat', {
      method: 'POST',
      body: JSON.stringify({ message }),
    });
  },

  /** 流式对话：POST /api/chat?stream=1，SSE 逐块解析，支持多轮（sessionId）。 */
  async sendMessageStream(
    message: string,
    sessionId: string,
    handlers: ChatStreamHandlers
  ): Promise<void> {
    let res: Response;
    try {
      res = await fetch(`${API_BASE}/api/chat?stream=1`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
        body: JSON.stringify({ message, sessionId }),
      });
    } catch {
      handlers.onError(offlineError());
      return;
    }
    if (!res.ok || !res.body) {
      handlers.onError(new Error(`对话接口返回异常（HTTP ${res.status}）`));
      return;
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let done = false;

    // 逐块读取，按空行切分 SSE 事件
    while (true) {
      const { done: streamDone, value } = await reader.read();
      if (streamDone) break;
      buffer += decoder.decode(value, { stream: true });

      const parts = buffer.split('\n\n');
      buffer = parts.pop() || '';
      for (const part of parts) {
        const line = part.trim();
        if (!line.startsWith('data:')) continue;
        const payload = line.slice(5).trim();
        if (!payload) continue;
        let evt: { type: string; content?: string; data?: Product[]; error?: string };
        try {
          evt = JSON.parse(payload);
        } catch {
          continue;
        }
        if (evt.type === 'delta' && evt.content) handlers.onDelta(evt.content);
        else if (evt.type === 'products' && evt.data) handlers.onProducts(evt.data);
        else if (evt.type === 'error') handlers.onError(new Error(evt.error || '流式响应出错'));
        else if (evt.type === 'done') {
          done = true;
          handlers.onDone();
        }
      }
    }

    if (!done) handlers.onDone();
  },
};

// Agent 服务（后端无单查接口，列表获取后本地筛选）
export const agentService = {
  async getAgents(): Promise<Agent[]> {
    return request<Agent[]>('/api/agents');
  },

  async getAgentById(id: string): Promise<Agent | undefined> {
    const agents = await request<Agent[]>('/api/agents');
    return agents.find((a) => a.id === id);
  },

  async triggerAgent(id: string, action = 'start'): Promise<{ success: boolean; message: string }> {
    const data = await request<{ agentId: string; action: string; message: string }>(
      '/api/agents',
      {
        method: 'POST',
        body: JSON.stringify({ agentId: id, action }),
      }
    );
    return { success: true, message: data.message };
  },

  /** 编排图拓扑（GET /api/agents/graph）：失败时抛错，由页面提示后端未连接 */
  async getGraph(): Promise<OrchestrationGraph> {
    return request<OrchestrationGraph>('/api/agents/graph');
  },

  /** 执行一次 LangGraph 编排（POST /api/agents/run）：失败时抛错，不返回占位数据 */
  async runOrchestration(options: OrchestrationRunOptions = {}): Promise<OrchestrationResult> {
    return request<OrchestrationResult>('/api/agents/run', {
      method: 'POST',
      body: JSON.stringify(options),
    });
  },
};

// 投放计划服务
export const campaignService = {
  async getCampaigns(): Promise<CampaignPlan[]> {
    return request<CampaignPlan[]>('/api/campaigns');
  },

  async getCampaignById(id: string): Promise<CampaignPlan> {
    return request<CampaignPlan>(`/api/campaigns?id=${encodeURIComponent(id)}`);
  },
};

// 一键推广服务
export const promoteService = {
  async createTask(productId: string, budget: number): Promise<PromoteTask> {
    return request<PromoteTask>('/api/promote', {
      method: 'POST',
      body: JSON.stringify({ productId, budget }),
    });
  },

  async getTaskStatus(taskId: string): Promise<PromoteTask> {
    return request<PromoteTask>(`/api/promote?taskId=${encodeURIComponent(taskId)}`);
  },
};

// 首页 / 数据看板统计服务（同一接口，返回后端真实聚合结果）
export const dashboardService = {
  async getStats(): Promise<DashboardStats> {
    return request<DashboardStats>('/api/dashboard/stats');
  },
};