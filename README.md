# RAG Knowledge Base

**企业级中文知识库问答系统** — 从文档入库到可引用的流式回答，再到评测与 Agent 接入，一条链路打通。

> 上传制度/手册/技术文档 → 混合检索 + 智能编排 → 带引用的可信答案  
> 权限可控 · 可观测 · 可评测 · 可被外部 Agent 调用

---

## 为什么值得看

多数 Demo 停在「能聊几句」。本项目把生产里真正卡住人的能力做进了产品：

| 能力 | 说明 |
|------|------|
| **中文混合检索** | pgvector 向量召回 + zhparser 全文检索，RRF 融合，不是只靠 embedding |
| **带权限的知识** | 文档 `permission_tags` + 用户角色标签交集过滤，检索与列表同一套规则 |
| **可信回答** | SSE 流式输出、强制引用片段编号、在线 AnswerVerifier、拒答闸门 |
| **智能检索编排** | LangGraph 子图：Query 路由（rewrite / HyDE / multi-query）+ Agent 多轮检索 |
| **异步入库** | Docling 解析 → 切分嵌入 → Celery 任务；支持按 `chunk_hash` 增量重建 |
| **Agent 就绪** | 同进程挂载 MCP（Streamable HTTP），JWT 与 REST 同一身份 |
| **离线评测** | RAGAS 指标 + Bad Case 归因，方便对照改检索与生成 |

---

## 产品能力一览

- **知识库管理**：PDF / DOCX / Markdown / HTML 上传，COS 对象存储，进度可轮询  
- **对话问答**：多轮上下文、引用卡片、可追踪的检索与路由过程  
- **RBAC**：管理员 / 普通用户，角色权限标签驱动文档可见范围  
- **限流与语义缓存**：保护上游模型配额，相似问题可加速响应  
- **可观测性**：LangSmith Trace 透传，前端可对照排查  

---

## 技术架构

```text
┌─────────────┐     SSE / REST / MCP      ┌──────────────────────────────┐
│  React 前端  │ ◄──────────────────────► │  FastAPI  API  +  /mcp       │
└─────────────┘                           │  ChatService · DocumentSvc   │
                                          └──────────────┬───────────────┘
                                                         │
              ┌──────────────────────────────────────────┼────────────────┐
              ▼                                          ▼                ▼
     LangGraph 检索子图                          Celery 入库 Worker    Redis Stack
     route / plan ⇄ retrieve                     Docling → 切分嵌入   缓存 · 限流 · Broker
              │                                          │
              ▼                                          ▼
     HybridRetriever（向量 + 关键词 + RRF）      PostgreSQL（pgvector + zhparser）
     + DashScope（Qwen / Embedding / Rerank）            + 腾讯云 COS
```

**栈速览**

| 层 | 选型 |
|----|------|
| 前端 | React · Vite · Ant Design · TanStack Query |
| API | FastAPI · JWT · OpenAPI 生成客户端 |
| RAG 编排 | LangGraph（检索子图：路由 / Agent 多轮检索） |
| 模型 | 阿里云 DashScope：`qwen-plus` / `text-embedding-v3` / `qwen3-rerank` |
| 存储 | PostgreSQL + pgvector + zhparser · Redis Stack · 腾讯云 COS |
| 任务 | Celery · Docling 解析 · 递归字符切分 |
| 评测 | RAGAS |

---

## 快速开始

### 1. 准备环境

- Python ≥ 3.13（[uv](https://github.com/astral-sh/uv)）
- Node.js（npm）
- Docker（Postgres + Redis）
- DashScope API Key、腾讯云 COS 凭证

### 2. 启动基础设施

```bash
cp .env.example .env
# 编辑 .env：数据库、COS、EMBEDDING_*、CHAT_*、JWT_SECRET 等

docker compose up -d --build
```

### 3. 后端

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```

另开终端启动 Celery（Windows 建议 solo 池）：

```bash
cd backend
uv run celery -A app.celery_app.celery_app worker --loglevel=INFO --pool=solo
```

### 4. 前端

```bash
cd frontend
npm install
npm run gen:api   # 需后端已启动，拉取 OpenAPI
npm run dev
```

浏览器打开 `http://localhost:5173`。首次启动会按 `.env` 中的 `DEFAULT_ADMIN_*` 种子管理员账号。

---

## 仓库结构

```text
rag-knowledge-base/
├── backend/          # FastAPI · RAG · Celery · MCP
├── frontend/         # 管理台与对话 UI
├── docs/             # 评测样例、已知问题档案等
├── docker-compose.yml
└── .env.example
```

---

## 适合谁

- 需要 **中文企业文档问答** 且必须有 **权限隔离** 的团队  
- 想把知识库 **接到 Cursor / 其它 Agent**（MCP）的工程同学  
- 学习 **可上线 RAG**：混合检索、拒答、评测、异步入库，而不是只调一个 Chat API  

---

## 路线与协作

- 默认分支：`master`（稳定主线）  
- 特性分支示例：`feat/llamaindex-hybrid`（LangGraph + LlamaIndex 数据面实验，经评审后合入）  
- 已知问题与修复优先级见 [`docs/known-issues.md`](docs/known-issues.md)（若该文件尚未合入主线，以对应分支为准）

---

## License

本仓库用途与许可以仓库所有者声明为准。欢迎 Star、提 Issue / PR。
