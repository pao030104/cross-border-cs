# 跨境电商多语言售后智能客服

> 面向出海电商卖家的多语言售后智能客服系统。
> 买家用自己的语言提问，AI 自动理解、检索知识库、调用订单/物流 API，生成对应语言的回复。
> 小商家请不起多语种客服团队，用 AI 替代。

---

## 快速开始

```bash
# 1. 安装 Python 依赖
pip install -r requirements.txt

# 2. 安装前端依赖（可选，如需前端界面）
cd frontend && npm install && cd ..

# 3. 生成 Mock 订单数据
python scripts/seed_data.py

# 4. 启动 Web 服务
python main.py

# 5. 启动前端开发服务器（另一终端）
cd frontend && npm run dev

# CLI 模式（无前端）
python main.py --cli
```

---

## 环境变量

| 变量 | 默认值 | 说明 |
|:----|:-------|:-----|
| `CS_API_KEY` | *(内嵌)* | LLM API Key |
| `CS_API_BASE` | `https://apihub.agnes-ai.com/v1` | API 地址 |
| `CS_API_MODEL` | `agnes-2.0-flash` | 模型名称 |
| `CS_JWT_SECRET` | *(内嵌)* | JWT 签名密钥 |
| `CS_DB_USER` | `root` | MySQL 用户名 |
| `CS_DB_PASSWORD` | `root` | MySQL 密码 |
| `CS_DB_NAME` | `cs_kf` | MySQL 数据库名 |
| `CS_LOG_LEVEL` | `INFO` | 日志级别 |
| `CS_RETRY_MAX` | `2` | LLM 调用重试次数 |

> 敏感信息（API Key / JWT Secret / 数据库密码）**必须**通过环境变量在生产环境覆盖。

---

## 五条设计原则

```
① 垂直领域  → 跨境电商多语言售后，不贪大
② 完整链路  → 从提问到解决，闭环
③ 有评估    → 每个版本有数据说话
④ 有优化    → 版本迭代，持续改进
⑤ 从 0 到 1 → 每版只加一件事，先跑通再迭代
```

---

## 当前版本：V6 ✅

**V6 核心能力**：安全加固 + 性能优化 + 生产级完善。
- ✅ API Key / JWT Secret / DB 密码全部支持环境变量覆盖
- ✅ 启动日志系统，通过 `CS_LOG_LEVEL` 控制日志级别
- ✅ ChromaDB 客户端连接池（单例模式，避免重复创建）
- ✅ httpx 连接池复用（减少 TCP 握手）
- ✅ LLM 调用自动重试（2 次，减少偶发超时）
- ✅ 启动时自动检测并构建知识库
- ✅ `scripts/build_knowledge_base.py` 独立构建脚本
- ✅ chromadb + passlib + PyJWT 依赖补全
- ✅ 前端 .gitignore 单独管理
- ✅ README 目录结构修复
- ✅ 以下 V5 能力全部保留

```
python main.py                              # 启动 Web 服务 -> http://localhost:8000
python main.py --cli                        # CLI 模式（自动启用 RAG + 工具）
python main.py --port 8080                  # 自定义端口
python main.py --reload                     # 开发热重载
python scripts/seed_data.py                 # 生成/刷新 Mock 订单数据
python scripts/build_knowledge_base.py      # 构建/重建知识库向量库
python scripts/test_eval.py                 # 运行自动化评估
cd frontend && npm run dev                  # 前端开发服务器（端口 5173）
```

---

## 版本路线图

| 版本 | 核心能力 | 状态 |
|:----|:---------|:----:|
| V0 | 可行性验证（直接对话测 LLM 多语言能力） | ✅ |
| V1 | 命令行多语言问答原型 | ✅ |
| V2 | +RAG 知识库（ChromaDB 检索） | ✅ |
| V3 | +工具调用（Mock 查订单/物流/退款） | ✅ |
| V4 | +前端聊天界面（SSE 流式输出） | ✅ |
| V5 | +生产级完善（转人工、会话持久化、评估脚本） | ✅ |
| V6 | +安全加固 + 性能优化（环境变量、连接池、日志） | ✅ 当前 |

---

## 目录结构

```
cross-border-cs/
│
├── main.py                      # FastAPI 入口（V4+）
├── config.py                    # 集中配置（V6+ 支持环境变量）
├── requirements.txt             # Python 依赖（V6+ 补全）
│
├── agent/                       # Agent 核心逻辑
│   ├── __init__.py
│   ├── router.py                # Agent 主路由（V1+, V6+ 连接池）
│   └── tools/                   # 工具调用（V3+）
│       ├── __init__.py
│       ├── registry.py          # 工具注册 + 调度
│       ├── order_tool.py        # 查订单状态
│       ├── tracking_tool.py     # 查物流轨迹
│       ├── refund_tool.py       # 查退款规则
│       └── handoff_tool.py      # 转人工（V5+）
│
├── core/                        # 核心基础设施
│   ├── __init__.py
│   ├── database.py              # MySQL 连接池
│   ├── auth.py                  # JWT 认证（V6+）
│   ├── embedder.py              # 文本向量化（V2+）
│   ├── retriever.py             # 向量检索 ChromaDB（V6+ 单例）
│   ├── knowledge_base.py        # 知识库管理（V2+）
│   ├── language.py              # 语言检测（V1+）
│   └── storage.py               # 对话记录存储（V1+）
│
├── data/                        # 数据目录
│   ├── knowledge_base.json      # 售后知识库（52 条规则）
│   ├── mock_orders.json         # Mock 订单
│   ├── mock_tracking.json       # Mock 物流轨迹
│   ├── chromadb/                # ChromaDB 向量存储
│   └── conversations/           # 对话记录（JSON 文件）
│
├── frontend/                    # Vue 3 前端（V4+）
│   ├── src/
│   │   ├── main.js              # Vue 入口
│   │   ├── App.vue              # 根组件
│   │   ├── api/index.js         # API 客户端
│   │   ├── router/index.js      # 路由
│   │   ├── styles/variables.css # 设计令牌
│   │   ├── views/               # 页面组件
│   │   │   ├── ChatView.vue     # 聊天
│   │   │   ├── LoginView.vue    # 登录
│   │   │   ├── DashboardView.vue# 数据面板
│   │   │   ├── KnowledgeView.vue# 知识库管理
│   │   │   └── HandoffView.vue  # 人工客服工作台
│   │   └── components/
│   │       └── Sidebar.vue      # 侧边栏
│   ├── index.html
│   ├── vite.config.js           # Vite 配置（含 API 代理）
│   └── package.json
│
├── scripts/                     # 工具脚本
│   ├── seed_data.py             # Mock 数据生成（V3+）
│   ├── build_knowledge_base.py  # 知识库构建（V6+）
│   ├── test_eval.py             # 自动化评估（V5+）
│   └── pressure_test.py         # 压力测试（V5+）
│
└── README.md                    # 本文件
```

> 每个文件旁的 `（Vx+）` 标注了该文件从哪个版本开始引入。
> 目录结构随项目版本同步更新。

---

## 技术栈

| 层 | 技术 | 用途 |
|:--|:-----|:------|
| LLM | Agnes AI / 兼容 OpenAI API | 多语言理解、意图识别、推理、回复生成 |
| 后端框架 | FastAPI | HTTP 服务、SSE 流式输出 |
| 向量数据库 | ChromaDB | 知识库向量存储和检索 |
| RAG | Embedding + ChromaDB + LLM | 检索增强生成 |
| 语言检测 | langdetect | 自动识别买家语言 |
| 前端 | Vue 3 + Vite | 聊天界面 + 管理面板 |
| 数据存储 | JSON + ChromaDB（V6+ 日志+环境变量） | 对话记录持久化 |
| 认证 | JWT + bcrypt | 用户登录和权限控制 |
| 数据库 | MySQL（仅认证） | 用户管理 |

---

## 架构图（V6 当前）

```
┌──────────────────────────────────────────┐
│        Vue 3 前端 (frontend/)            │
│  聊天 · 数据面板 · 知识库 · 客服工作台    │
│  SSE 流式渲染 + 转人工按钮 + 状态指示     │
└──────────────┬───────────────────────────┘
               │  POST /chat (SSE)
               │  API /api/*
               │  Vite 代理 -> FastAPI
               ▼
┌──────────────────────────────────────────┐
│     FastAPI (main.py)                    │
│  V6: logging 系统 + 启动自检             │
│  SSE EventSourceResponse                 │
│  事件: rag_sources -> tool_call -> token  │
│        -> handoff -> metadata -> done     │
│  API: session/handoff/feedback/status    │
│       auth / knowledge CRUD               │
└──────────────┬───────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────┐
│      agent/router.py                     │
│  1. detect_language()                    │
│  2. RAG 检索 ChromaDB（Top-3）           │
│  3. 首次 LLM 调用（非流式，检查 tools）  │
│  4. 有 tool_calls -> 执行工具（含转人工）│
│  5. 二次 LLM 调用（stream=True）         │
│  6. 检查 [HANDOFF] 标记 / tool 转人工    │
│  7. 逐 token yield 给 SSE               │
│  V6: httpx 连接池 + 自动重试             │
└──────┬──────────────────────┬────────────┘
       │                      │
       ▼                      ▼
┌──────────────┐   ┌──────────────────────────┐
│  ChromaDB    │   │   agent/tools/*          │
│  知识库向量   │   │  order/tracking/refund  │
│  52 条规则   │   │  request_human_handoff   │
│  V6: 单例    │   └──────────────────────────┘
└──────────────┘               │
       │                      │
       └──────┬───────────────┘
              ▼
┌──────────────────────────────────────────┐
│   LLM (Agnes AI)                         │
│   SYSTEM_PROMPT + RAG 上下文 + 工具结果   │
│   转人工规则：无法解决 -> 调 handoff 工具 │
└──────────────────────────────────────────┘
```

---

## 开发规范

### 代码风格
- Python 3.10+，`async/await` 异步
- 类型注解：所有函数参数和返回值建议标注
- 导入顺序：标准库 -> 第三方 -> 本地模块
- 日志：使用 `from config import logger; logger.info(...)` 而非 `print`

### Git 提交
```
[版本] 改动内容 + 原因

示例:
  V6: 安全加固 + 环境变量支持
  V6: ChromaDB 客户端单例优化
```

### 评估规范
每个版本用同一套测试集跑分，确保可比性。
评估脚本：`scripts/test_eval.py`

---

## 关键决策记录

| # | 决策 | 原因 |
|:-:|:----|:-----|
| 1 | 不引入 LangChain | 项目规模小，asyncio 编排足够 |
| 2 | ChromaDB 而非 Pinecone | 零运维，文件级存储 |
| 3 | 工具调用先 Mock | 业务逻辑先跑通，API 对接是纯配置 |
| 4 | SSE 而非 WebSocket | 更简单，单向推送足够；无需额外依赖 |
| 5 | 直连 Agnes AI 而非走 CC Switch | CC Switch 会注入 Codex 系统提示，覆盖客服 Prompt |
| 6 | 转人工双重触发：Function Calling + 文本标记 | LLM 调用 tool 不稳定，文本 `[HANDOFF]` 标记作为兜底 |
| 7 | 评估脚本用真实 LLM 而非 Mock | 客服回复质量依赖模型能力，Mock 无法反映真实表现 |
| 8 | V6 环境变量而非 .env 文件 | 保持简单，os.environ 0 依赖，兼容 Docker/K8s |