#!/bin/bash
# 启动 AI NPC 后端服务
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  echo "创建虚拟环境..."
  python3 -m venv .venv
fi

source .venv/bin/activate
pip install -q -r requirements.txt

echo "启动 FastAPI 服务: http://127.0.0.1:8000"
echo "API 文档: http://127.0.0.1:8000/docs | Web Demo: http://127.0.0.1:8000/static/demo.html"
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
