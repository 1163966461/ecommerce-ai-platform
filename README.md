# E-commerce AI Platform

一个面向电商场景的 AI 应用平台，包含三大核心模块：

> **声明**：本项目为个人技术实践项目，与任何企业无隶属或合作关系。项目中的品牌名、店铺名、商品及投放数据均为虚构演示内容，仅用于展示电商场景下的 AI 应用工程实现。

1. **AI 购物助手** — 对话式选购、降价提醒、评价拆解、参数比对
2. **AI 投放中枢** — 四大 Agent 协同架构（兴趣推理 / 创意 / 选品 / 出价）
3. **AI 一键推广** — 全流程自动化投放

前端：**Vue 3 + Vite + TypeScript + Tailwind CSS v4**
后端：**FastAPI + SQLAlchemy 2.0 + MySQL + LangGraph 编排 Harness**

其中「AI 投放中枢」的四大 Agent 由 **LangGraph 状态图**真实编排
（supervisor 模式，条件路由 + 回环），并配套 **prompt / skill / MCP** 三个可选模块，
详见 [`docs/HARNESS.md`](docs/HARNESS.md)。

## 目录结构

```
ecommerce-ai-platform/
├── frontend/                    # Vue 3 前端（Vite）
│   ├── src/
│   │   ├── main.ts              # 应用入口
│   │   ├── App.vue              # 根布局（侧边栏 + 路由出口）
│   │   ├── router/index.ts      # 路由表（9 个页面 + 404 重定向）
│   │   ├── views/               # 页面组件
│   │   │   ├── HomeView.vue             # 首页
│   │   │   ├── shopping-assistant/      # 对话选购 / 参数比对 / 降价提醒 / 评价拆解
│   │   │   ├── ad-center/               # 投放中枢主页 / Agent 管理 / 数据看板
│   │   │   └── AutoPromoteView.vue      # AI 一键推广
│   │   ├── components/          # 局部组件（layout / home / ad-center / shopping-assistant）
│   │   ├── lib/
│   │   │   ├── services/api.ts  # API 服务层（统一解包后端响应）
│   │   │   ├── types/           # 全局类型定义
│   │   │   ├── mock/data.ts     # 内置 Mock 数据
│   │   │   └── utils.ts         # cn() 等工具函数
│   │   └── styles/global.css    # Tailwind v4 主题与暗色变量
│   ├── vite.config.ts
│   └── .env.example
├── backend/                     # FastAPI 后端
│   ├── app/
│   │   ├── harness/             # Agent 编排 Harness（LangGraph 状态图 / 工具 / 追踪）
│   │   ├── prompts/             # prompt 模块：版本化提示词注册表 + 工具 schema
│   │   ├── skills/              # skill 模块：四个可复用能力技能
│   │   ├── mcp/                 # MCP 模块：协议实现 + 内置服务器 + 工具节点桥接
│   │   ├── routers/             # API 路由（含 /api/agents/graph、/api/agents/run）
│   │   └── ...                  # config / models / schemas / serializers / seed
│   ├── tests/                   # smoke_test / harness_test / modules_test
│   ├── requirements.txt
│   └── .env.example
├── docs/HARNESS.md              # Agent 编排 Harness 架构说明
├── DESIGN.md                    # 设计规范（色彩 / 字体 / 圆角 / 动效）
├── PRD.md                       # 产品需求说明书
└── start-dev.bat                # 一键启动前后端（Windows）
```

## 快速开始

### 1. 启动后端（FastAPI，:8000）

```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows；macOS/Linux 用 source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env         # 按需修改数据库连接
uvicorn app.main:app --reload --port 8000
```

- 接口文档：http://localhost:8000/docs
- 数据库：MySQL 5.7+ / 8.0，需先创建 `ecommerce_ai` 数据库
- Python **3.10+**（LangGraph 要求），依赖中含 `langgraph` / `langchain-core`
- 首次启动自动建表并灌入种子数据（`AUTO_SEED=true`）

### 2. 启动前端（Vite，:3000）

```bash
cd frontend
npm install
npm run dev
```

- 前端页面：http://localhost:3000
- 环境变量（见 `frontend/.env.example`）：
  - `VITE_API_BASE`：后端地址，默认 `http://localhost:8000`
  - `VITE_USE_MOCK`：设为 `true` 时使用内置 Mock 数据，无需启动后端

### 3. 一键启动（Windows）

双击根目录 `start-dev.bat`，脚本会在两个独立窗口分别拉起后端（8000）与前端（3000）。

## 常用命令

前端（在 `frontend/` 下执行）：

| 命令 | 说明 |
|---|---|
| `npm run dev` | 启动开发服务器（热更新，:3000） |
| `npm run build` | 生产构建，输出到 `dist/` |
| `npm run preview` | 本地预览生产构建结果 |
| `npm run type-check` | `vue-tsc` 类型检查 |

后端（在 `backend/` 下执行）：

| 命令 | 说明 |
|---|---|
| `uvicorn app.main:app --reload --port 8000` | 启动开发服务 |
| `python -m tests.smoke_test` | API 冒烟测试（默认临时 SQLite，无需 MySQL；28 条断言） |
| `python -m tests.harness_test` | 编排 Harness 测试（图结构 / 状态合并 / 双引擎 / 优化回路；44 条断言） |
| `python -m tests.modules_test` | prompt / skill / MCP 三模块测试（106 条断言） |

三个测试均可离线运行，无需 MySQL 与 LLM Key。

## Agent 编排（LangGraph）

四大 Agent 以 **supervisor 模式状态图**编排，可在页面「投放中枢 → Agent 管理」查看实时拓扑，
也可直接调用接口：

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/agents/graph` | 图拓扑：节点 / 边 / 执行模式 / 工具 / MCP / 能力探测 |
| POST | `/api/agents/run` | 执行一次编排，返回 runId、各节点产出、时间线与追踪 |
| GET | `/api/system/capabilities` | prompt / skill / MCP 三模块可用性 |
| GET | `/api/system/prompts` | 提示词模板与版本列表 |
| GET | `/api/system/tools` | 工具清单（经 MCP 暴露） |
| GET | `/api/system/skills` | 技能清单与 Agent 映射 |

执行模式：`full`（默认）/ `audience` / `creative` / `selection` / `bidding`，支持 `agents`、`skip`、
`maxSteps` 与 `optimize`（ROI 不达标时重跑创意与出价）。未安装 langgraph 或图执行异常时，
Harness 自动降级为内置顺序执行器；未安装 `mcp` SDK 时外部 MCP 服务器不可用，但内置服务器与
图执行不受影响。详见 [`docs/HARNESS.md`](docs/HARNESS.md)。

## 接口约定

所有接口统一返回 `{ success: boolean, data?: any, error?: string }`，前端在 `frontend/src/lib/services/api.ts` 中通过 `request<T>()` 统一解包，页面不直接调用 `fetch`。完整接口清单见 `backend/README.md`。

## 设计规范

视觉规范见 `DESIGN.md`：主色为品牌靛蓝 `#4F46E5`（渐变至 `#7C3AED`），整体暗色主题（背景 `#0A0A0F`，卡片 `#141420` / `#1E1E2E`），字体栈含 PingFang SC / Microsoft YaHei。