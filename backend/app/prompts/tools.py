"""提示词模块内的工具（Function Calling）定义集合。

把大模型可调用的工具 schema 与提示词放在同一处管理，便于：

- **一致性**：工具描述与对应 Agent 的提示词版本同步演进；
- **可列举**：``/api/system/tools`` 可直接输出全部工具元数据；
- **可复用**：购物助手对话、Harness 工具节点、MCP 桥接共用同一份 schema。

schema 采用 OpenAI Function Calling 格式（``{"type": "function", "function": {...}}``），
GLM / OpenAI 兼容协议可直接使用。工具名与 ``app.harness.toolbox`` 内置实现一一对应。
"""

from __future__ import annotations

from typing import Any, Dict, List

# 工具 schema：与 harness.toolbox.TOOL_SPECS 的实现同名
_FUNCTION_TOOLS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_products",
            "description": (
                "查询平台商品库。当用户想让你推荐商品、比较参数、询问价格或"
                "评价销量时，先调用本工具拿到真实商品数据，再基于数据回答。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "description": "商品类目，可选，如：数码配件、智能穿戴",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "返回的商品数量，默认 3，最大 6",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "category_benchmark",
            "description": "查询指定类目的广告投放基准数据（CPM / CTR / CVR / 竞争度 / 客单价）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "description": "商品类目名称"},
                },
                "required": ["category"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "build_audience",
            "description": "根据商品特征推理目标受众画像，返回人群标签、规模与匹配度。",
            "parameters": {
                "type": "object",
                "properties": {
                    "product": {
                        "type": "object",
                        "description": "商品对象（含类目、价格等）",
                    },
                    "goal": {
                        "type": "string",
                        "description": "投放目标：conversion / awareness / roi",
                    },
                },
                "required": ["product"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_creatives",
            "description": "为商品生成多个角度的广告创意（标题 + 素材要点）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "product": {"type": "object", "description": "商品对象"},
                    "audience": {"type": "object", "description": "目标人群（可选）"},
                    "goal": {"type": "string", "description": "投放目标"},
                },
                "required": ["product"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "rank_products",
            "description": "按投放目标给候选商品打分排序，返回主推与备选。",
            "parameters": {
                "type": "object",
                "properties": {
                    "products": {"type": "array", "description": "候选商品数组"},
                    "goal": {"type": "string", "description": "投放目标"},
                },
                "required": ["products"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "estimate_roi",
            "description": "基于类目基准与预算估算曝光 / 点击 / 转化 / 营收 / ROI / CPA。",
            "parameters": {
                "type": "object",
                "properties": {
                    "benchmark": {"type": "object", "description": "类目基准数据"},
                    "budget": {"type": "number", "description": "预算（元）"},
                    "product": {
                        "type": "object",
                        "description": "商品对象（用于客单价）",
                    },
                },
                "required": ["benchmark", "budget"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "plan_bidding",
            "description": "制定 oCPM 出价与预算分阶段分配方案，含止损护栏。",
            "parameters": {
                "type": "object",
                "properties": {
                    "benchmark": {"type": "object", "description": "类目基准数据"},
                    "budget": {"type": "number", "description": "预算（元）"},
                    "targetRoi": {"type": "number", "description": "目标 ROI"},
                },
                "required": ["benchmark", "budget"],
            },
        },
    },
]

# name -> schema 索引
_BY_NAME: Dict[str, Dict[str, Any]] = {
    item["function"]["name"]: item for item in _FUNCTION_TOOLS
}


def tool_names() -> List[str]:
    """全部工具名（按注册顺序）。"""
    return list(_BY_NAME)


def get_tool(name: str) -> Dict[str, Any] | None:
    """按名取工具 schema；不存在返回 None。"""
    return _BY_NAME.get(name)


def tool_meta() -> List[Dict[str, Any]]:
    """工具元数据（供 /api/system/tools 展示，不含完整参数 schema）。"""
    return [
        {
            "name": name,
            "description": item["function"].get("description", ""),
            "parameters": sorted(
                (item["function"].get("parameters") or {}).get("properties", {}).keys()
            ),
            "required": list(
                (item["function"].get("parameters") or {}).get("required") or []
            ),
        }
        for name, item in _BY_NAME.items()
    ]


TOOL_DEFINITIONS = _FUNCTION_TOOLS

__all__ = ["TOOL_DEFINITIONS", "get_tool", "tool_names", "tool_meta"]
