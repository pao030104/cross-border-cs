# ============================================================
# 跨境电商多语言售后客服 — Docker 多阶段构建
#
# 构建:
#   docker build -t cross-border-cs .
#
# 运行:
#   docker run -p 8000:8000 cross-border-cs
#
# 或使用 docker-compose（含 MySQL）:
#   docker compose up -d
# ============================================================

# ─── Stage 1: 构建前端（Vue + Vite） ─────────────────────
FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend

# 先装依赖（利用 Docker 层缓存）
COPY frontend/package*.json ./
RUN npm ci

# 构建
COPY frontend/ ./
RUN npm run build

# ─── Stage 2: Python 后端 ────────────────────────────────
FROM python:3.12-slim

WORKDIR /app

# 安装系统依赖（ChromaDB 需要 gcc 编译 onnxruntime 相关）
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# 先装 Python 依赖（利用 Docker 层缓存）
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 从前端构建产物中拷贝静态文件
COPY --from=frontend-builder /app/frontend/dist /app/dist

# 拷贝后端代码
COPY agent/ /app/agent/
COPY core/ /app/core/
COPY data/ /app/data/
COPY scripts/ /app/scripts/
COPY templates/ /app/templates/
COPY config.py main.py ./

# 创建非 root 用户
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

# 服务端口
EXPOSE 8000

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

# 启动（环境变量通过 -e 或 .env 注入）
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
