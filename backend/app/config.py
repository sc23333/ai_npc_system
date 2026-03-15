"""应用配置"""
import os
from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """应用设置"""

    app_name: str = "AI NPC 系统"
    debug: bool = True  # 开发时默认开启，便于排查工具调用

    # API
    api_prefix: str = "/api/v1"

    # LLM：优先 DeepSeek，其次 OpenAI（均通过 OpenAI 兼容接口）
    deepseek_api_key: str = ""  # 优先使用，支持环境变量 DEEPSEEK_API_KEY
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-chat"  # 或 deepseek-reasoner（思考链）
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    # 高德地图（MCP 风格工具，用于 POI 搜索、天气、路线等）
    amap_api_key: str = ""  # 高德 Web 服务 Key，支持环境变量 AMAP_API_KEY

    # 数据库
    database_url: str = "sqlite:///./data/npc_memory.db"

    # 记忆配置
    short_term_ttl_seconds: int = 3600  # 1小时
    short_term_max_messages: int = 20
    long_term_retrieve_k: int = 5

    @property
    def db_path(self) -> Path:
        """SQLite 数据库路径"""
        url = self.database_url
        if url.startswith("sqlite:///"):
            path = url.replace("sqlite:///", "")
            return Path(path)
        return Path("./data/npc_memory.db")

    class Config:
        # 优先从项目根目录加载 .env（uvicorn 从 backend/ 启动时默认只读 backend/.env）
        env_file = [
            str(Path(__file__).resolve().parent.parent.parent / ".env"),  # 项目根
            ".env",  # 当前工作目录
        ]
        extra = "ignore"


settings = Settings()
