# 跨境电商多语言售后智能客服

> 面向出海电商卖家的多语言售后智能客服系统。
> 买家用自己的语言提问，AI 自动理解、检索知识库、调用订单/物流 API，生成对应语言的回复。
> 小商家请不起多语种客服团队，用 AI 替代。

---

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 启动 Web 服务（V4 默认）
python main.py

# CLI 模式（兼容 V3）
python main.py --cli
```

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

## 当前版本：V4 ✅

**V4 核心能力**：Web 聊天界面，告别 CLI。
- ✅ FastAPI + SSE 流式输出，逐字显示回复
- ✅ 多语言聊天气泡 UI（用户右 / AI 左）
- ✅ 前端展示 RAG 知识来源 + 工具调用信息
- ✅ Markdown 回复渲染（marked.js CDN）
- ✅ 历史会话管理 + 新会话
- ✅ 复制回复、自动滚底、响应式设计
- ✅ `python main.py --cli` 保留 CLI 模式

```
python main.py                        # 启动 Web 服务 → http://localhost:8000
python main.py --cli                  # CLI 模式（自动启用 RAG + 工具）
python main.py --port 8080            # 自定义端口
python main.py --reload               # 开发热重载
python scripts/seed_data.py           # 生成/刷新 Mock 订单数据
python scripts/build_knowledge_base.py # 重新构建知识库
```

---

## 版本路线图

| 版本 | 核心能力 | 状态 |
|:----|:---------|:----:|
| V0 | 可行性验证（直接对话测 LLM 多语言能力） | ✅ |
| V1 | 命令行多语言问答原型 | ✅ |
| V2 | +RAG 知识库（ChromaDB 检索） | ✅ |
| V3 | +工具调用（Mock 查订单/物流/退款） | ✅ |
| V4 | +前端聊天界面（SSE 流式输出） | ✅ 当前 |
| V5 | +生产级完善（转人工、评估看板、真实 API） | ◻️ |

---

## 目录结构

```
cross-border-cs/
│
├── main.py                      # CLI 入口（V1+，V4 改为 FastAPI）
├── config.py                    # 集中配置
├── requirements.txt             # Python 依赖
│
├── agent/                       # Agent 核心逻辑
│   ├── __init__.py
│   ├── router.py                # Agent 主路由（V1+）
│   └── tools/                   # 工具调用（V3+）
│       ├── __init__.py
│       ├── order_tool.py        # 查订单状态
│       ├── tracking_tool.py     # 查物流轨迹
│       └── refund_tool.py       # 查退款规则
│
├── core/                        # 核心基础设施
│   ├── __init__.py
│   ├── embedder.py              # 文本向量化（V2+）
│   ├── retriever.py             # 向量检索 ChromaDB（V2+）
│   ├── knowledge_base.py        # 知识库管理（V2+）
│   ├── language.py              # 语言检测（V1+）
│   └── storage.py               # 对话记录存储（V1+）
│
├── data/                        # 数据目录
│   ├── knowledge_base.json      # 售后知识库（V2+）
│   └── conversations/           # 对话记录
│
├── templates/                   # 前端页面（V4+）
│   └── chat.html                # 聊天界面
│
├── scripts/                     # 工具脚本
│   ├── build_knowledge_base.py  # 构建知识库
│   ├── test_eval.py             # 自动化评估（V1+）
│   └── seed_data.py             # Mock 数据生成（V3+ ✅）
│
└── docs/                        # 文档
    └── architecture.md          # 详细架构说明
```

> 每个文件旁的 `（Vx+）` 标注了该文件从哪个版本开始引入。
> 目录结构随项目版本同步更新。

---

## 技术栈

| 层 | 技术 | 用途 |
|:--|:-----|:------|
| LLM | Agnes AI / Claude API | 多语言理解、意图识别、推理、回复生成 |
| 后端框架 | FastAPI | HTTP 服务、SSE 流式输出 |
| 向量数据库 | ChromaDB | 知识库向量存储和检索 |
| RAG | Embedding + ChromaDB + LLM | 检索增强生成 |
| 语言检测 | langdetect | 自动识别买家语言 |
| 前端 | 原生 HTML + CSS + JS | 聊天界面 |
| 数据存储 | JSON → SQLite | 对话记录持久化 |

---

## 架构图（V4 当前）

```
┌─────────────────────────────────────────┐
│       浏览器 (chat.html)                │
│  聊天气泡 UI + SSE 流式渲染             │
└──────────────┬──────────────────────────┘
               │  POST /chat (SSE)
               ▼
┌─────────────────────────────────────────┐
│     FastAPI (main.py)                   │
│  SSE EventSourceResponse                │
│  事件: rag_sources → tool_call → token  │
│        → metadata → done                │
└──────────────┬──────────────────────────┘
               │
               ▼
┌─────────────────────────────────────────┐
│      agent/router.py                    │
│  1. detect_language()                   │
│  2. RAG 检索 ChromaDB（Top-3）          │
│  3. 首次 LLM 调用（非流式，检查 tools） │
│  4. 有 tool_calls → 执行工具            │
│  5. 二次 LLM 调用（stream=True）         │
│  6. 逐 token yield 给 SSE               │
└──────┬──────────────────────┬───────────┘
       │                      │
       ▼                      ▼
┌──────────────┐   ┌──────────────────────┐
│  ChromaDB    │   │   agent/tools/*      │
│  知识库向量   │   │  order/tracking/    │
│  52 条规则   │   │  refund (Mock)       │
└──────────────┘   └──────────────────────┘
       │                      │
       └──────┬───────────────┘
              ▼
┌─────────────────────────────────────────┐
│   LLM (Agnes AI)                        │
│   SYSTEM_PROMPT + RAG 上下文 + 工具结果 │
└─────────────────────────────────────────┘
```

> 四层架构：前端 → API 服务 → Agent 路由 → LLM。V4 新增 SSE 流式层，逐字推送回复到浏览器。

---

## 开发规范

### 代码风格
- Python 3.10+，`async/await` 异步
- 类型注解：所有函数参数和返回值必须标注
- 导入顺序：标准库 → 第三方 → 本地模块

### Git 提交
```
[版本] 改动内容 + 原因

示例:
  V1: CLI 多语言问答原型，支持中/英/西
  V2: 接入 ChromaDB 知识库检索
```

### 评估规范
每个版本用同一套测试集跑分，确保可比性。
评估脚本：`scripts/test_eval.py`

---

## 目录变迁记录

```
V0:  项目初始化，目录骨架
V1:  新增 agent/router.py, core/language.py, core/storage.py, main.py, config.py
V2:  新增 core/embedder.py, core/retriever.py, core/knowledge_base.py, data/knowledge_base.json
V3:  新增 agent/tools/*, scripts/seed_data.py, data/mock_*.json
V4:  main.py 重构为 FastAPI → 新增 templates/chat.html, agent/router.py 新增 chat_stream ← 当前
V5:  新增 scripts/build_knowledge_base.py, docs/
```

---

## 关键决策记录

| # | 决策 | 原因 |
|:-:|:----|:-----|
| 1 | 不引入 LangChain | 项目规模小，asyncio 编排足够 |
| 2 | ChromaDB 而非 Pinecone | 零运维，文件级存储 |
| 3 | 工具调用先 Mock | 业务逻辑先跑通，API 对接是纯配置 |
| 4 | SSE 而非 WebSocket | 更简单，单向推送足够；StreamingResponse 而非 sse_starlette 以减少依赖 |
| 5 | 直连 Agnes AI 而非走 CC Switch | CC Switch 会注入 Codex 系统提示，覆盖客服 Prompt |

---

## 关联文档

- 项目规划：[[跨境电商多语言售后智能客服]]（Obsidian）
- 项目说明：[[跨境电商多语言售后智能客服-项目说明]]（Obsidian）
