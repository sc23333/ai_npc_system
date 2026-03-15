"""FastAPI 主应用 - AI NPC 对话系统"""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.api.routes import router
from app.memory.storage import init_memory_db

_STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

# 调试模式：将 Agent 工具调用日志输出到控制台
if settings.debug:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    db_dir = settings.db_path.parent
    db_dir.mkdir(parents=True, exist_ok=True)
    init_memory_db(settings.db_path)
    if settings.debug:
        has_amap = bool((settings.amap_api_key or "").strip())
        logging.getLogger("ai_npc").warning(
            "[启动] AMAP_API_KEY 已加载: %s (高德天气/POI 需要)",
            "是" if has_amap else "否，工具将返回提示",
        )
    yield
    # 关闭时清理（如需要）


app = FastAPI(
    title=settings.app_name,
    description="基于 LangGraph 的智能 NPC 对话系统",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS - 允许 Godot 等前端跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 路由
app.include_router(router, prefix=settings.api_prefix)

# 静态文件（Web Demo 页面）
if _STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")


@app.get("/")
async def root():
    """根路径"""
    return {
        "name": settings.app_name,
        "version": "0.1.0",
        "docs": "/docs",
        "api": settings.api_prefix,
    }
