"""
MCP (Model Context Protocol) 风格的工具调用
标准化外部工具调用接口，支持 Agent 动态选择工具

高德地图 MCP 工具（POI 搜索、天气、地理编码）已接入 app/skills/amap_skill.py，
通过 LangChain Tool 暴露给 NPC Agent，命名与 amap-mcp-server 保持一致：
- amap_maps_text_search: POI 关键词搜索
- amap_maps_weather: 城市天气查询
- amap_maps_geo: 地理编码（地址转经纬度）
配置 AMAP_API_KEY 后可启用真实高德 API 调用。
"""
from typing import Any, Callable, Optional
from pydantic import BaseModel, Field


class ToolDefinition(BaseModel):
    """工具定义 - MCP 协议风格"""
    name: str
    description: str
    parameters: dict = Field(default_factory=dict)
    handler: Optional[Callable] = None


# 工具注册表
_TOOL_REGISTRY: dict[str, ToolDefinition] = {}


def register_tool(name: str, description: str, parameters: dict, handler: Callable):
    """注册一个 MCP 工具"""
    _TOOL_REGISTRY[name] = ToolDefinition(
        name=name,
        description=description,
        parameters=parameters,
        handler=handler,
    )


def get_available_tools() -> list[dict]:
    """获取所有可用工具的描述（供 LLM 选择）"""
    return [
        {
            "name": t.name,
            "description": t.description,
            "parameters": t.parameters,
        }
        for t in _TOOL_REGISTRY.values()
    ]


def execute_tool(name: str, params: dict) -> Any:
    """执行指定工具"""
    tool = _TOOL_REGISTRY.get(name)
    if not tool or not tool.handler:
        return {"error": f"未知工具: {name}"}
    try:
        return tool.handler(**params)
    except Exception as e:
        return {"error": str(e)}


# ============ 注册内置 Demo 工具 ============

def _get_time_tool() -> str:
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _calc_tool(expression: str) -> str:
    try:
        # 安全计算：仅允许基本运算
        allowed = set("0123456789+-*/(). ")
        if not all(c in allowed for c in expression):
            return "表达式包含非法字符"
        return str(eval(expression))
    except Exception as e:
        return f"计算错误: {e}"


register_tool(
    "get_time",
    "获取当前系统时间",
    {"type": "object", "properties": {}},
    lambda: _get_time_tool(),
)
register_tool(
    "calc",
    "简单数学计算，支持 + - * / ( )",
    {"type": "object", "properties": {"expression": {"type": "string"}}},
    lambda expression: _calc_tool(expression),
)
