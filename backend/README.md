# E-commerce AI Platform · Python 后端

本目录是电商 AI 平台的 Python 后端，采用 **FastAPI + MySQL + SQLAlchemy** 实现，为 Vue 3 前端（`frontend/`）提供全部接口。四大 Agent 由 **LangGraph 状态图**编排，架构说明见 [`../docs/HARNESS.md`](../docs/HARNESS.md)。

## 技术栈

- Python **3.10+**（LangGraph 要求）
- FastAPI（自动生成 OpenAPI 文档 `/docs`）
- SQLAlchemy 2.0 ORM + PyMySQL 驱动
- MySQL 5.7+ / 8.0（utf8mb4）
- **LangGraph 状态图** + langchain-core（Agent 编排 Harness）

## 目录结构

```
backend/
├── app/
│   ├── main.py          # FastAPI 入口（CORS、建表、种子数据）
│   ├── config.py        # 环境变量配置（.env）
│   ├── database.py      # 引擎与会话管理
│   ├── models.py        # 6 张表的 ORM 模型
│   ├── schemas.py       # Pydantic 请求模型
│   ├── serializers.py   # ORM -> 前端驼峰 JSON
│   ├── seed.py          # 种子数据（与前端 mock/data.ts 一致）
│   ├── harness/         # Agent 编排 Harness（state / registry / toolbox /
│   │                    #   capabilities / tracing / nodes / graph / runner）
│   ├── prompts/         # prompt 模块：版本化提示词注册表 + 工具 schema
│   ├── skills/          # skill 模块：受众分析 / 创意生成 / 选品排序 / 出价优化
│   ├── mcp/             # MCP 模块：协议实现 + 内置 in-process 服务器 + 工具节点桥接
│   └── routers/         # API 路由（7 组业务路由 + system 能力路由）
├── tests/
│   ├── smoke_test.py    # API 冒烟测试（28 条断言）
│   ├── harness_test.py  # 编排 Harness 测试（44 条断言）
│   └── modules_test.py  # prompt / skill / MCP 测试（106 条断言）
├── requirements.txt
└── .env.example
```

## 快速开始

```bash
cd backend

# 1. 安装依赖（建议使用虚拟环境）
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt

# 2. 创建数据库（MySQL 中执行）
# CREATE DATABASE ecommerce_ai DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

# 3. 配置连接
copy .env.example .env       # 修改 DATABASE_URL 中的账号密码

# 4. 启动（自动建表 + 灌入种子数据）
uvicorn app.main:app --reload --port 8000

# 5. 查看自动生成的接口文档
# http://localhost:8000/docs
```

## 测试

三个测试均默认使用临时 SQLite（无需 MySQL），且不依赖 LLM Key，可离线运行：

```bash
python -m tests.smoke_test     # API 冒烟测试，含编排与系统能力接口（28 条断言）
python -m tests.harness_test   # 编排 Harness：图结构 / 状态合并 / 双引擎 / 优化回路（44 条断言）
python -m tests.modules_test   # prompt / skill / MCP 三模块（106 条断言）
```

## 接口一览

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | /api/products | 商品列表（支持 category / id 参数） |
| POST | /api/products | 2-4 件商品多维对比 |
| POST | /api/chat | AI 购物助手对话 |
| GET | /api/reviews | 评价列表 + AI 好差评分析 |
| GET | /api/price-alerts | 降价提醒列表 |
| POST | /api/price-alerts | 设置降价提醒 |
| GET | /api/agents | 四大 Agent 状态与日志 |
| POST | /api/agents | Agent 启停控制（`action="run"` 时附带编排结果） |
| GET | /api/agents/graph | LangGraph 编排图拓扑（节点 / 边 / 模式 / 工具 / MCP / 能力） |
| POST | /api/agents/run | 执行一次编排，返回 runId、节点产出、时间线与追踪 |
| GET | /api/campaigns | 投放计划列表 / 详情 |
| POST | /api/promote | 创建一键推广任务 |
| GET | /api/promote | 推广任务查询 |
| GET | /api/dashboard/stats | 首页数据概览 |
| GET | /api/system/capabilities | prompt / skill / MCP 三模块探测结果与统计 |
| GET | /api/system/prompts | 提示词模板列表（支持 `?module=` 过滤） |
| GET | /api/system/tools | 工具清单（经 MCP 服务器暴露的元数据） |
| GET | /api/system/skills | 技能清单与 Agent 映射 |

所有接口统一返回 `{ success: boolean, data?: any, error?: string }`。

## Agent 编排（LangGraph Harness）

四大 Agent（兴趣推理 → 创意 → 选品 → 出价）由 `app/harness/` 的 LangGraph 状态图编排：

- **图结构**：`__start__ → supervisor --条件边--> {4 个 Agent, __end__}`，每个 Agent 完成后
  回到 supervisor 形成调度环，支持多轮返工与优化回路。
- **执行模式**：`full`（默认）/ `audience` / `creative` / `selection` / `bidding`，
  另支持 `agents`、`skip`、`maxSteps`、`optimize`（ROI 不达标时重跑创意与出价）。
- **双引擎**：默认走 langgraph 编译图；未安装 langgraph 或图执行异常时自动降级为内置顺序
  执行器，产出结构一致（`engine` 字段标记实际引擎）。
- **可选模块**：`prompts`（版本化提示词）、`skills`（能力技能）、`mcp`（工具协议）通过
  `harness/capabilities.py` 软探测接入，任一缺失不影响图运行；是否可用见
  `GET /api/system/capabilities`。
- **工具**：7 个纯函数工具（`build_audience`、`category_benchmark`、`generate_creatives`、
  `get_products`、`rank_products`、`estimate_roi`、`plan_bidding`）经内置 MCP 服务器
  `ecommerce-platform` 暴露，运行时数据由路由层通过 `context` 注入，工具层不直连数据库。

## 前端联调

前端（Vue 3 + Vite，端口 3000）调用 Python API 时，在 `frontend/src/lib/services/api.ts` 中将请求指向 `http://localhost:8000` 即可，CORS 已在 `app/config.py` 中放行。推荐通过 `frontend/.env` 中的 `VITE_API_BASE=http://localhost:8000` 环境变量注入（参见 `frontend/.env.example`）。
