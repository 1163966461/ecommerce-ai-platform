# Agent 编排 Harness 架构说明

本文档描述 `backend/app/harness/` 编排核心的设计目标、目录职责、运行机制与扩展方式，
以及配套的 `prompts` / `skills` / `mcp` 三个可选模块如何被 Harness 探测与接入。

> 适用版本：后端 Python 3.10+ / LangGraph 1.2.x；所有内容与 `backend/app/` 下实现一一对应。

## 1. 设计目标

AI 投放中枢的四大 Agent（用户兴趣推理 / 创意 / 选品 / 出价）不再是页面上的静态卡片，
而是由 **LangGraph 状态图**真实编排的可执行流程。Harness 承担四项职责：

| 目标 | 落地方式 |
|---|---|
| 可编排 | `StateGraph` 编译成 supervisor 模式状态图，条件边动态派发下一个 Agent |
| 可降级 | 未装 langgraph、图执行异常或未配 LLM Key 时，自动降级为内置顺序执行器，语义一致 |
| 可观测 | 每次运行产出 `events` 时间线、节点级 `trace`（span + 计数）与结构化 `agents[]` 产出 |
| 可扩展 | prompt / skill / MCP 三个模块通过软依赖探测接入，新增 Agent、工具或模型不改动核心 |

四层模块的边界是：**Harness 只依赖 Python 标准库与可选 langgraph，不直接 import
`app.prompts` / `app.skills` / `app.mcp`**，三者缺失时功能自动回退，接口契约不变。

## 2. 目录职责

```
backend/app/harness/
├── __init__.py        # 对外统一出口（run_orchestration / graph_topology / capability_report ...）
├── state.py           # OrchestrationState 状态 Schema、AgentOutput、merge_dict reducer
├── registry.py        # AgentSpec 注册表：key / node / agent_id / skill / prompt / tools / order、MODE_PLANS
├── toolbox.py         # 内置确定性工具集（7 个纯函数）+ 品类基准与人群库
├── capabilities.py    # 软依赖探测层：统一入口 render_prompt / run_skill / call_tool
├── tracing.py         # TraceRecorder + ContextVar 注入（node_span / current_tracer）
├── nodes.py           # supervisor_node、route_supervisor、四个 Agent 节点实现
├── graph.py           # StateGraph 构建、编译缓存、图拓扑描述与 MCP 拓扑
└── runner.py          # 双引擎执行入口（run_orchestration / iter_orchestration）
```

## 3. 状态 Schema

`OrchestrationState`（`state.py`，`TypedDict, total=False`）是图的唯一数据载体，只允许放
dict / list / str / int / bool，**不放数据库会话或客户端对象**（数据由 API 层预取后经
`context` 注入）。

| 字段 | 说明 |
|---|---|
| `run_id` / `goal` / `mode` / `request` / `context` | 运行标识、目标、模式与输入（context 含 `product` / `catalog`） |
| `order` / `pending` / `next_agent` | 执行计划与调度游标 |
| `completed` / `skipped` / `outputs` | 已完成节点、跳过节点、各节点产出（按 agent key 索引） |
| `events` / `errors` / `steps` / `max_steps` | 时间线事件、错误、步数与护栏上限 |
| `passes` / `finished` / `llm_used` | 优化回路轮次、是否收敛、是否真实调用过大模型 |

`completed` / `events` / `errors` 使用 `operator.add` reducer 做追加合并；`outputs` 使用
`merge_dict` 合并，保证条件边多轮调度时状态不会被覆盖。

## 4. 图结构（supervisor 模式）

```
__start__ ──▶ supervisor ──条件边──▶ { interest_agent | creative_agent | selection_agent | bidding_agent | __end__ }
                  ▲                                                        │
                  └────────────────── 普通边（回环，回到调度器）────────────┘
```

- **调度器**：`supervisor_node` 首次调度发出 `plan` 事件；随后按 `pending` 逐个派发，
  校验 `max_steps` 护栏，并在需要时触发优化回路。
- **四个 Agent 节点**：`make_agent_node(key)` 生成，节点内先取上游产出组装 payload，
  再经 `capabilities.call_skill()` 执行；skill 缺失时才退回 `nodes.py` 中的确定性实现。
- **回环**：每个 Agent 节点执行完都回到 `supervisor`，由调度器决定下一跳或结束，
  这是整个编排能做多轮返工的基础。

执行模式由 `MODE_PLANS` 定义：

| mode | 参与节点 |
|---|---|
| `full`（默认） | interest → creative → selection → bidding |
| `audience` | interest |
| `creative` | interest → creative |
| `selection` | interest → selection |
| `bidding` | interest → selection → bidding |

其他调度参数：`agents`（显式指定节点集合）、`skip`（排除节点）、`max_steps`（默认 8，护栏为 `max_steps * 2 + 4`）。
**优化回路**：`optimize=True` 且预估 ROI 低于 `targetRoi` 时，第二轮只重跑
`REOPTIMIZE_PLAN = ("creative", "bidding")`，且 `passes` 上限 1 轮。

## 5. 双引擎执行

`runner.py` 提供统一入口，调用方无需关心实际引擎：

1. **langgraph（默认）**：`get_graph()` 编译 `StateGraph` 并按 `lru_cache` 缓存，
   以 `recursion_limit = max_steps * 2 + 8` 执行；`tracer.engine` 标记为 `langgraph`。
2. **builtin（降级）**：未安装 langgraph 或图执行抛错时，改用 `_run_builtin` 顺序执行器，
   产出结构与 langgraph 一致，`tracer.engine` 标记为 `builtin`。

```python
from app.harness import run_orchestration, build_initial_state

result = run_orchestration(
    {"productId": "p001", "budget": 5000, "goal": "conversion"},
    context={"product": {...}, "catalog": [...]},
    mode="full",          # full / audience / creative / selection / bidding
    agents=None,          # 显式指定节点，如 ["bidding"]
    skip=["creative"],    # 排除节点
    max_steps=8,
)
```

返回结构（`orchestration_result()`）关键字段：

```
runId / status / engine / pattern / mode / goal
order / completed / skipped / steps / passes / finished / llmUsed / latencyMs
agents[]     # agent / agentId / node / title / summary / data / source / skill / tools / latencyMs / passIndex
outputs      # 各节点原始结构化产出
timeline[]   # type / ts（plan · dispatch · agent.end · reoptimize · run.end · run.guard）
errors[] / trace / capabilities / summary
```

## 6. 能力探测层（capabilities.py）

三个可选模块通过**约定入口名**被探测，探测结果缓存在 `_PROBE_CACHE`，`reset_probes()` 可重置：

| 模块 | 约定入口 | 探测结果键 | 缺失时的行为 |
|---|---|---|---|
| `app/prompts/` | `render_prompt(name, *, version=None, **vars)` | `prompts` | 节点跳过提示词渲染，直接使用结构化产出 |
| `app/skills/` | `run_skill(name, payload, context)` | `skills` | 回退到 `nodes.py` 内置确定性实现 |
| `app/mcp/` | `call_tool(name, payload=None, context=None)` | `mcp` | 回退到 `toolbox.execute_tool`（`_channel: "local"`） |

`_accepts_context()` 通过 `inspect.signature` 判断入口是否接受第三位置参数 `context`，
因此三参（新签名）与两参（旧签名）实现都能被正确调用。

**工具通道**：`capabilities.call_tool()` 优先走 MCP，返回体附加 `_channel: "mcp"`；
未注册或不可用时回退内置工具，附加 `_channel: "local"`。对外输出前会经 `public_view()`
剥离所有 `_` 前缀的内部字段，避免内部标记泄漏到 API 响应。

`capability_report()` 返回 `{"prompts": bool, "skills": bool, "mcp": bool}`，
即 `GET /api/system/capabilities` 中的 `capabilities` 段。

## 7. 运行追踪

`tracing.py` 的 `TraceRecorder` 记录 run_id、engine、started_at、spans 与计数。
由于图节点是进程内缓存的纯函数、无法携带运行时对象，当前 tracer 通过
**ContextVar** 注入（`use_tracer()` / `reset_tracer()` / `current_tracer()`），
`node_span()` 因此在 langgraph 与 builtin 两种引擎下都能产生一致的节点级 span。

## 8. prompts / skills / mcp 模块摘要

- **`app/prompts/`**：版本化提示词注册表（`PromptRegistry`）。当前 **13 个模板 / 18 个版本 /
  4 个模块**（`shopping_assistant`、`review_analysis`、`promote`、`ad_center`），
  `ad_center.*` 四个 Agent 提示词生效版本为 v1.1.0；同时提供 7 个 OpenAI function-calling
  工具 schema（`app/prompts/tools.py`）。原 `app/prompts.py` 已迁移并删除。
- **`app/skills/`**：`Skill` 基类 + `SkillRegistry` + 四个内置技能
  （`audience_analysis` / `creative_generation` / `product_selection` / `bid_optimization`），
  与图内节点共用同一实现，保证「单独调用」与「图内执行」结果一致。
- **`app/mcp/`**：JSON-RPC 2.0 / MCP 协议实现（协议版本 `2024-11-05`）+ 内置
  in-process 服务器 `ecommerce-platform`（暴露 toolbox 全部 7 个工具）+ LangGraph 工具节点桥接
  （`build_langchain_tools()` / `build_tool_node()` / `build_tool_subgraph()`）。
  外部 `stdio` / `sse` 服务器通过环境变量 `MCP_SERVERS`（JSON 数组）声明，需先安装官方
  `mcp` SDK；**未安装时降级不影响内置服务器与图执行**。

> `ToolNode` 依赖 LangGraph 运行时注入，不能脱离图上下文直接 `invoke()`；
> 验证与调用需经编译后的子图（`build_tool_subgraph()`）。

## 9. 扩展方式

| 想做的事 | 改动点 |
|---|---|
| 新增一个 Agent 节点 | 在 `registry.py` 的 `AGENT_SPECS` 增加 `AgentSpec`；在 `nodes.py` 注册 `AGENT_NODE_FUNCS`；`graph.py` 自动接入条件边 |
| 新增一个工具 | 在 `toolbox.py` 加纯函数并登记 `TOOL_SPECS`；MCP 内置服务器会自动暴露；如需 function-calling，再补 `prompts/tools.py` |
| 新增一个技能 | 在 `skills/builtin.py` 实现 `Skill` 子类并注册；在其 `prompt` 字段引用提示词模板名 |
| 新增提示词版本 | 在 `prompts/templates.py` 追加同 name 的新版本并用 `set_current` 指定生效版本 |
| 接入外部 MCP 服务器 | 配置 `.env` 的 `MCP_SERVERS`，并 `pip install mcp` |

## 10. 接口契约

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/agents` | 四大 Agent 状态与日志（契约不变） |
| POST | `/api/agents` | Agent 启停；`action="run"` 时附带编排结果 |
| GET | `/api/agents/graph` | 编排图拓扑（节点 / 边 / 模式 / 工具 / MCP / 能力探测） |
| POST | `/api/agents/run` | 执行一次编排，返回上文结构化结果 |
| GET | `/api/system/capabilities` | 三模块探测结果 + 各模块统计 |
| GET | `/api/system/prompts` | 提示词模板列表（支持 `?module=` 过滤） |
| GET | `/api/system/tools` | 工具清单（经 MCP 暴露的元数据） |
| GET | `/api/system/skills` | 技能清单与 Agent 映射 |

响应统一为 `{ success: boolean, data?: any, error?: string }`。
前端在 `frontend/src/lib/services/api.ts` 中通过 `agentService.getGraph()` /
`runOrchestration()` 消费；接口不可用时降级为 `frontend/src/lib/mock/data.ts` 的
`mockOrchestrationGraph` 静态拓扑，页面顶部以「后端未连接」提示。

## 11. 测试

```bash
cd backend

python -m tests.harness_test   # 编排核心：图结构、状态合并、双引擎执行、优化回路（44 条断言）
python -m tests.modules_test   # prompt / skill / mcp 三模块（106 条断言）
python -m tests.smoke_test     # API 冒烟测试，含编排与系统接口（28 条断言）
```

三个测试均不依赖 MySQL（默认使用临时 SQLite）与 LLM Key，可离线运行。