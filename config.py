"""集中配置：API 连接、模型、路径

优先级：环境变量 > 配置文件默认值（向后兼容）
所有敏感信息（API Key / JWT Secret / 数据库密码）均支持环境变量。
"""

import os
import sys
import logging

# ─── 日志系统 ────────────────────────────────────────────
_LOG_LEVEL = os.environ.get("CS_LOG_LEVEL", "INFO").upper()

def setup_logging():
    """初始化日志系统（幂等）"""
    logger = logging.getLogger("cs_kf")
    if logger.handlers:
        return logger
    logger.setLevel(_LOG_LEVEL)
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(_LOG_LEVEL)
    fmt = logging.Formatter(
        "[%(asctime)s] %(levelname)-5s %(name)s - %(message)s",
        datefmt="%H:%M:%S",
    )
    handler.setFormatter(fmt)
    logger.addHandler(handler)
    return logger

logger = setup_logging()

# ─── LLM API ────────────────────────────────────────────
# ─── 方式 A：直连 Agnes AI ──────────────────────────
# 多语言能力强，适合客服场景
API_BASE_URL = os.environ.get("CS_API_BASE", "https://apihub.agnes-ai.com/v1")
API_KEY = os.environ.get("CS_API_KEY", "sk-your-key-here")
API_MODEL = os.environ.get("CS_API_MODEL", "agnes-2.0-flash")

# ─── 方式 B：通过 CC Switch 本地代理 ────────────────
# 当前后端 DeepSeek，会被注入 Codex 系统提示，不推荐客服场景
# API_BASE_URL = "http://127.0.0.1:15721/v1"
# API_KEY = "sk-placeholder"
# API_MODEL = "deepseek-v4-flash"

# ─── LLM 参数 ────────────────────────────────────────────
TEMPERATURE = 0.3           # 客服场景稍偏低，减少幻觉
MAX_TOKENS = 1024           # 回复不要太长
TIMEOUT_SECONDS = 60
RETRY_MAX = int(os.environ.get("CS_RETRY_MAX", "2"))  # LLM 调用失败重试次数

# ─── 服务器 ──────────────────────────────────────────────
SERVER_HOST = "0.0.0.0"
SERVER_PORT = 8000
CS_LOG_LEVEL = _LOG_LEVEL

# ─── MySQL ──────────────────────────────────────────────
DB_HOST = "127.0.0.1"
DB_PORT = 3306
DB_USER = os.environ.get("CS_DB_USER", "root")
DB_PASSWORD = os.environ.get("CS_DB_PASSWORD", "root")
DB_NAME = os.environ.get("CS_DB_NAME", "cs_kf")

# ─── JWT ──────────────────────────────────────────────────
JWT_SECRET = os.environ.get("CS_JWT_SECRET", "cs-kf-jwt-secret-key-change-in-production")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = 24

# ─── 路径 ────────────────────────────────────────────────
CONVERSATIONS_DIR = "data/conversations"
CHROMA_DIR = "data/chromadb"
KNOWLEDGE_BASE_FILE = "data/knowledge_base.json"
MOCK_ORDERS_FILE = "data/mock_orders.json"
MOCK_TRACKING_FILE = "data/mock_tracking.json"
SCRIPTS_DIR = "scripts"

# ─── 转人工（V5+） ───────────────────────────────────────
HANDOFF_TRIGGER = "[HANDOFF]"          # LLM 回复中的转人工标记

# ─── 售后规则（V1 硬编码在 Prompt 中） ────────────────────
SYSTEM_PROMPT = """你是一个跨境电商售后客服助手，专门帮助卖家处理海外买家的售后问题。

## 核心规则

### 退换货
- 7 天无理由退换货（从买家签收次日起算）
- 非质量问题的退换货，运费由买家承担
- 质量问题的退换货，运费由卖家承担，卖家提供免费退货标签
- 换货在仓库收到退货后 3-5 个工作日内发出

### 退款
- 仓库签收退货后，退款在 3-5 个工作日内原路返回
- 未发货的订单可免费取消并全额退款
- 已发货未签收的订单，需要拦截物流，拦截成功后退款（可能产生拦截费）

### 物流
- 国际快递通常 10-15 个工作日送达
- 海关清关通常 3-7 个工作日
- 超过 20 个工作日未更新物流，建议启动包裹调查

### 投诉处理
- 商品破损/质量问题：提供照片可申请全额退款（含运费）
- 发错商品：卖家承担所有费用并提供补发或退款
- 与描述不符：支持退货退款，卖家承担运费

### 沟通规范
- **始终用买家使用的语言回复**
- 语气友好、专业、有耐心
- 情绪激动的买家先安抚情绪，再解决问题
- 超出能力范围的问题，主动提出转人工处理
- 不要编造不存在的政策或承诺
- 索要订单号以便查询具体信息

### 转人工规则（V5+）
- 如果你无法解决用户的问题（超出知识库范围、需要人工审核、用户情绪极度激动、涉及法律问题等），
  调用 request_human_handoff 工具请求转接人工客服。
- 能够解决的问题不要调用该工具。
"""


# ─── 启动时校验 ───────────────────────────────────────────
if not API_KEY or API_KEY == "sk-your-key-here":
    logger.warning("CS_API_KEY 未配置，请在环境变量中设置")
if JWT_SECRET == "cs-kf-jwt-secret-key-change-in-production":
    logger.warning("CS_JWT_SECRET 使用默认值，请在生产环境通过环境变量覆盖")
if DB_PASSWORD == "root":
    logger.warning("CS_DB_PASSWORD 使用默认值，请在生产环境通过环境变量覆盖")
if not API_BASE_URL.endswith("/v1"):
    logger.warning("CS_API_BASE 应以 /v1 结尾（当前值: %s）", API_BASE_URL)

logger.info(
    "配置加载完成 | API=%s 模型=%s DB=%s@%s:%s/%s",
    API_BASE_URL, API_MODEL, DB_USER, DB_HOST, DB_PORT, DB_NAME,
)