# AI NPC 游戏系统

基于 LangGraph 开发的智能 NPC 对话系统。用户通过与智能 NPC 对话，系统根据用户偏好与 NPC 设定提供个性化问答。

## 技术栈

- **后端**: FastAPI、LangGraph、SQLite
- **前端**: Godot 4（游戏客户端）
- **核心能力**: Agent Skill、Tool calling、分层记忆、SSE 实时流式对话
- **扩展**: MCP 协议（标准化外部工具调用）、Qdrant（长期记忆向量检索）

## 项目结构

```
ai_npc_system/
├── backend/                 # FastAPI 后端
│   ├── app/
│   │   ├── agents/          # LangGraph NPC Agent
│   │   ├── api/             # API 路由
│   │   ├── memory/          # 分层记忆（SQLite）
│   │   ├── skills/          # Agent Skill 模块
│   │   └── tools/           # MCP 工具
│   ├── data/                # SQLite 数据目录（自动创建）
│   ├── static/              # 静态文件（含 Web Demo）
│   └── requirements.txt
├── godot_client/            # Godot 4 前端
│   ├── project.godot
│   ├── scenes/
│   └── scripts/
└── README.md
```

## 快速开始

### 1. 克隆与安装

```bash
git clone https://github.com/<你的用户名>/ai_npc_system.git
cd ai_npc_system/backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. 配置 API Key（可选）

未配置时使用 Mock 回复。**推荐 DeepSeek**：

```bash
export DEEPSEEK_API_KEY=sk-xxx
# 或复制 .env.example 为 .env 后编辑
```

### 3. 启动服务

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 4. 在浏览器中体验（推荐）

启动后在浏览器访问：

| 链接 | 说明 |
|------|------|
| [Web 对话 Demo](http://127.0.0.1:8000/static/demo.html) | **推荐** - 选择 NPC，输入消息即可对话 |
| [API 文档](http://127.0.0.1:8000/docs) | Swagger 接口说明与调试 |
| [健康检查](http://127.0.0.1:8000/api/v1/health) | 服务状态 |

### 5. Godot 客户端（可选）

若需在像素风游戏中体验，可安装 [Godot 4](https://godotengine.org/download)，导入 `godot_client/project.godot` 并运行。详见下方「Godot 客户端」章节。

---

## Godot 客户端

1. **安装 Godot 4** - 前往 [官网](https://godotengine.org/download) 下载（推荐 4.2+）
2. **导入项目** - 项目管理器 → 导入 → 选择 `godot_client/project.godot`
3. **运行** - 确保后端已启动，点击 ▶ 或按 F5

| 操作 | 按键 |
|------|------|
| 移动 | WASD 或 方向键 |
| 与 NPC 对话 | 走近 NPC 后按 **E** 或 **Enter** |
| 关闭对话 | **Esc** |

## 核心功能

### 分层记忆机制

- **短期记忆**：对话上下文 + TTL，存储在 SQLite `chat_messages` 表
- **长期记忆**：`memories` 表，支持过期时间（可选接入 Qdrant 向量检索）
- **混合检索**：根据对话查询匹配历史信息，供 Agent 生成个性化回复

### Agent Skill 与 Tool Calling

- 不同 NPC 人设绑定不同技能模块（如天气、情绪反应）
- 技能以 LangChain Tool 形式暴露，LLM 可主动调用
- 通过 MCP 协议可扩展外部工具（规划中）

### SSE 实时交互

- `GET /api/v1/chat/stream?user_id=&npc_id=&message=&session_id=` 支持流式输出
- Godot / Web 前端可实时显示打字机效果

## 预置 NPC

| ID | 名称 | 技能 |
|----|------|------|
| merchant | 杂货商老王 | weather, emotion |
| elder | 村长张老 | emotion |

## 环境变量

| 变量 | 说明 |
|------|------|
| **DEEPSEEK_API_KEY** | DeepSeek API Key，**主模型**，支持系统环境变量 |
| DEEPSEEK_BASE_URL | DeepSeek 接口，默认 https://api.deepseek.com/v1 |
| DEEPSEEK_MODEL | 模型名，默认 deepseek-chat（或 deepseek-reasoner） |
| OPENAI_API_KEY | OpenAI API Key，备选 |
| DATABASE_URL | SQLite 路径，默认 sqlite:///./data/npc_memory.db |

## 推送到 GitHub

若要将本项目推到自己的 GitHub：

1. **在 GitHub 上新建仓库**  
   登录 GitHub → New repository → 仓库名如 `ai_npc_system` → **不要**勾选初始化 README

2. **在项目目录执行：**

```bash
cd /Applications/code_projects/ai_npc_system   # 或你的项目路径

git init
git add .
git commit -m "feat: AI NPC 对话系统 - LangGraph + 分层记忆"
git branch -M main
git remote add origin https://github.com/<你的用户名>/ai_npc_system.git
git push -u origin main
```

3. **把克隆链接中的 `<你的用户名>` 换成你的 GitHub 用户名**（快速开始里的示例需同步修改）

## 后续规划

- [ ] 接入 Qdrant 实现向量检索长期记忆
- [ ] MCP 标准化工具调用
- [ ] 用户偏好建模与动态技能匹配
- [ ] Godot 端 SSE 流式对话 UI
