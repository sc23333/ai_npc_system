"""
高德地图 MCP 风格技能 - 对接高德 Web 服务 API

提供 POI 搜索、天气查询、地理编码等能力，命名与 amap-mcp-server 保持一致，
便于后续切换为 MCP 协议或与 MCP 工具共存。
"""
from typing import Any
import logging

import httpx
from langchain_core.tools import tool

from .base import BaseSkill, SkillResult
from .registry import skill_registry

# 高德开放平台：https://console.amap.com/dev/
AMAP_BASE = "https://restapi.amap.com/v3"

# 常用城市名 -> adcode（天气 API 需要）
_CITY_ADCODE = {
    "北京": "110000", "上海": "310000", "广州": "440100", "深圳": "440300",
    "杭州": "330100", "成都": "510100", "武汉": "420100", "西安": "610100",
    "南京": "320100", "苏州": "320500", "重庆": "500000", "天津": "120000",
    "青岛": "370200", "厦门": "350200", "长沙": "430100", "沈阳": "210100",
    "大连": "210200", "哈尔滨": "230100", "济南": "370100", "郑州": "410100",
    "昆明": "530100", "南宁": "450100", "合肥": "340100", "福州": "350100",
}


def _get_key() -> str:
    from app.config import settings
    return (settings.amap_api_key or "").strip()


def _http_get(url: str, params: dict) -> dict:
    """同步 GET 请求高德 API（使用 httpx 规避 macOS urllib SSL 证书验证问题）"""
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            return resp.json()
    except Exception as e:
        return {"status": "0", "info": str(e), "infocode": "99999"}


# ---------- LangChain Tools（MCP 风格命名）----------

@tool
def amap_maps_text_search(keywords: str, city: str = "") -> str:
    """高德 POI 关键词搜索。适用于搜索景点、餐厅、酒店、商店等地点。参数: keywords(关键词), city(城市名可选)。"""
    key = _get_key()
    if not key:
        return "[高德] 请在 .env 中配置 AMAP_API_KEY 以使用 POI 搜索功能。"
    params = {"key": key, "keywords": keywords}
    if city:
        params["city"] = city
    data = _http_get(f"{AMAP_BASE}/place/text", params)
    if data.get("status") != "1":
        return f"[高德] 搜索失败: {data.get('info', '未知错误')}"
    pois = data.get("pois", [])
    if not pois:
        return f"未找到与「{keywords}」相关的地点。"
    lines = [f"共 {len(pois)} 条结果："]
    for i, p in enumerate(pois[:8], 1):
        name = p.get("name", "")
        addr = p.get("address", p.get("pname", "")) or "-"
        typ = p.get("type", "")
        lines.append(f"{i}. {name} | {addr}" + (f" [{typ}]" if typ else ""))
    return "\n".join(lines)


@tool
def amap_maps_weather(city: str) -> str:
    """查询城市天气。参数: city(城市名称，如北京、上海、杭州)。"""
    import logging
    from app.config import settings
    logger = logging.getLogger("ai_npc.amap")
    key = _get_key()
    if not key:
        msg = "[高德] 请在 .env 中配置 AMAP_API_KEY 以使用天气查询功能。"
        if settings.debug:
            logger.warning("[高德天气] Key 未配置，返回: %s", msg)
        return msg
    adcode = _CITY_ADCODE.get(city)
    if not adcode:
        geo = _http_get(f"{AMAP_BASE}/geocode/geo", {"key": key, "address": city})
        if geo.get("status") == "1" and geo.get("geocodes"):
            adcode = geo["geocodes"][0].get("adcode", "")
        if not adcode:
            adcode = "110000"
    params = {"key": key, "city": adcode}
    data = _http_get(f"{AMAP_BASE}/weather/weatherInfo", params)
    if data.get("status") != "1":
        err = f"[高德] 天气查询失败: {data.get('info', '未知错误')}"
        logger.warning("[高德天气] API 返回异常: status=%s info=%s", data.get("status"), data.get("info"))
        return err
    lives = data.get("lives", [])
    if not lives:
        return f"暂未获取到 {city} 的天气信息。"
    w = lives[0]
    temp = w.get("temperature", "-")
    weather = w.get("weather", "-")
    wind = w.get("windpower", "")
    humidity = w.get("humidity", "")
    result = f"{city}天气：{weather}，气温 {temp}°C" + (
        f"，{wind}级风" if wind else ""
    ) + (f"，湿度 {humidity}%" if humidity else "") + "。"
    logger.info("[高德天气] %s -> %s", city, result[:50])
    return result


@tool
def amap_maps_geo(address: str, city: str = "") -> str:
    """地理编码：将地址转为经纬度。参数: address(地址), city(城市名可选)。"""
    key = _get_key()
    if not key:
        return "[高德] 请在 .env 中配置 AMAP_API_KEY 以使用地理编码功能。"
    params = {"key": key, "address": address}
    if city:
        params["city"] = city
    data = _http_get(f"{AMAP_BASE}/geocode/geo", params)
    if data.get("status") != "1":
        return f"[高德] 地理编码失败: {data.get('info', '未知错误')}"
    geocodes = data.get("geocodes", [])
    if not geocodes:
        return f"未找到地址「{address}」的坐标。"
    g = geocodes[0]
    loc = g.get("location", "")
    formatted = g.get("formatted_address", address)
    return f"地址「{formatted}」的经纬度：{loc}"


def _get_amap_tools():
    return [amap_maps_text_search, amap_maps_weather, amap_maps_geo]


class AmapSkill(BaseSkill):
    """高德地图 MCP 风格技能：POI 搜索、天气、地理编码"""

    skill_id = "amap"
    name = "高德地图"
    description = "高德地图服务：POI 搜索、天气查询、地理编码，适用于问路、查天气、找地点"

    def execute(self, **kwargs: Any) -> SkillResult:
        # 直接执行逻辑较复杂，主要由 LLM 通过 Tool 调用
        return SkillResult(success=False, content="请通过 amap_maps_text_search / amap_maps_weather 等工具调用。")

    def get_tools(self):
        return _get_amap_tools()

    def can_use(self, npc_id: str) -> bool:
        # 有 Key 时对所有 NPC 开放（也可按人设限制）
        return True


# 始终注册，无 Key 时工具会返回友好提示
skill_registry.register(AmapSkill())
