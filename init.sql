-- ============================================================
-- 跨境电商多语言售后客服 — MySQL 初始化脚本
-- 由 docker-compose 的 docker-entrypoint-initdb.d 自动执行
-- ============================================================

CREATE DATABASE IF NOT EXISTS cs_kf
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE cs_kf;

-- ─── 用户表 ──────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id          VARCHAR(64)  PRIMARY KEY,
    username    VARCHAR(64)  UNIQUE NOT NULL,
    password    VARCHAR(256) NOT NULL,
    role        VARCHAR(16)  NOT NULL DEFAULT 'user',
    created_at  TIMESTAMP    DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
