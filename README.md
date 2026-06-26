<div align="center">

# 🌐 跨境电商多语言售后客服

**AI-Powered 多语言售后客服系统 — 买家用自己的语言提问，AI 自动回复**

[![Python](https://img.shields.io/badge/Python-3.12+-blue)]()
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-green)]()
[![Vue](https://img.shields.io/badge/Vue-3-42b883)]()
[![Tests](https://img.shields.io/badge/Tests-106_✔️-22c55e)]()
[![Docker](https://img.shields.io/badge/Docker-ready-2496ed)]()

</div>

---

## 📖 简介

面向出海电商卖家的智能售后客服。买家用自己的语言提问，AI 自动识别语言、检索知识库、调用订单/物流/退款 API，生成对应语言的回复。解决小商家请不起多语种客服团队的痛点。

**支持的 18 种语言**：中文、English、Español、日本語、한국어、Français、Deutsch、Português、العربية、Русский、Tiếng Việt、ภาษาไทย、Italiano、Nederlands、Türkçe、Bahasa Indonesia、Bahasa Melayu、हिन्दी

---

## ✨ 功能

| 功能 | 说明 |
|:----|:------|
| 🤖 **AI 自动回复** | 自动检测买家语言，检索知识库，生成对应语言回复 |
| 📚 **RAG 知识库** | 52 条售后规则（退换货/退款/物流/投诉），向量检索 Top-3 注入 Prompt |
| 🔧 **工具调用** | 查订单状态、物流轨迹、退款政策 — Mock 开发 → 真实 API 零切换 |
| 👤 **转人工** | Function Calling + 文本标记 [HANDOFF] 双重触发，LLM 搞不定的转人工 |
| 📊 **管理后台** | 数据面板（会话统计/满意度/语言分布）、知识库 CRUD、人工客服工作台 |
| 🔐 **权限系统** | JWT 多角色认证（admin / agent / user）+ bcrypt 密码加密 |
| 🐳 **Docker 支持** | 多阶段构建 + Compose 一键启动（含 MySQL） |
| ✅ **测试覆盖** | 106 个 pytest 测试，Mock 外部依赖，2.2s 跑完全部 |

---

## 🚀 快速开始

### 方式一：Docker 一键启动（推荐）

```bash
# 1. 克隆
git clone https://github.com/pao030104/cross-border-cs.git
cd cross-border-cs

# 2. 设置 API Key（必填）
export CS_API_KEY=your-api-key-here

# 3. 启动
docker compose up -d
```

打开 http://localhost:8000 → 看到聊天界面。

### 方式二：本地开发

```bash
# 后端
pip install -r requirements.txt
python main.py

# 前端（另一终端）
cd frontend && npm install && npm run dev
```

### 方式三：CLI 模式

```bash
python main.py --cli
```

---

## 🧪 测试

```bash
pytest tests/ -v              # 全部 106 个测试
pytest tests/test_language.py  # 语言检测测试
pytest tests/test_api.py       # API 端点测试
```

测试策略：不依赖外部服务 — ChromaDB、MySQL、LLM 全部 Mock。

---

## 🏗 架构

```
用户消息 → 语言检测 → RAG 检索 → LLM（带工具）→ 工具执行 → LLM（流式输出）
                                                                   ↓
                                                             回复给用户
```

关键设计：

| 原则 | 说明 |
|:-----|:------|
| **编排式多 Agent** | 语言检测 / RAG / 工具 / 回复 各司其职，通过 Context 字典传递数据 |
| **异步并行** | 无依赖步骤用 `asyncio.gather()` 并发执行 |
| **双重转人工** | Function Calling `request_human_handoff` + 回复文本 `[HANDOFF]` 标记互为兜底 |
| **注册表模式** | 工具 Handler 字典映射，加新工具只需加一行注册 |

---

## 🗂 目录结构

```
cross-border-cs/
├── main.py                 # FastAPI 入口
├── config.py               # 集中配置（环境变量）
├── agent/                  # Agent 核心逻辑
│   ├── router.py           # Agent 编排路由
│   └── tools/              # 工具调用
│       ├── registry.py     # 注册表 + 统一调度
│       ├── order_tool.py   # 查订单
│       ├── tracking_tool.py# 查物流
│       ├── refund_tool.py  # 查退款
│       └── handoff_tool.py # 转人工
├── core/                   # 基础设施
│   ├── language.py         # 语言检测（18 种）
│   ├── retriever.py        # RAG 检索
│   ├── knowledge_base.py   # 知识库 CRUD
│   ├── storage.py          # 会话持久化
│   ├── auth.py             # JWT 认证
│   └── database.py         # MySQL 连接池
├── frontend/               # Vue 3 前端
├── tests/                  # 106 个测试
├── Dockerfile              # 多阶段构建
├── docker-compose.yml      # 一键启动
└── init.sql                # 数据库初始化
```

---

## 📊 技术栈

| 层 | 技术 | 用途 |
|:--|:-----|:------|
| 模型 | Agnes AI / OpenAI 兼容 | 多语言理解 + 回复生成 |
| 后端 | FastAPI + httpx | SSE 流式输出 + 连接池 |
| 向量库 | ChromaDB (all-MiniLM-L6-v2) | 知识库检索 |
| 前端 | Vue 3 + Vite + Axios | 聊天界面 + 管理后台 |
| 认证 | JWT + bcrypt + MySQL | 多角色权限控制 |
| 部署 | Docker + Compose | 容器化一键启动 |

---

## 📈 版本路线

| 版本 | 核心能力 |
|:----|:---------|
| V1 | CLI 多语言问答 |
| V2 | + RAG 知识库检索 |
| V3 | + 工具调用（订单/物流/退款） |
| V4 | + 前端聊天界面（SSE 流式） |
| V5 | + 转人工 + 评估脚本 |
| V6 | + 管理后台（面板/知识库/客服工作台） |
| **V7** | **+ JWT 认证 + Docker + 106 测试 + Vue 前端** |

---

> 项目虽小，但涵盖了 AI 应用的完整链路：**语言识别 → RAG 检索 → 工具调用 → LLM 生成 → 转人工兜底**，每个环节都可以独立替换和扩展。
