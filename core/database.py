"""MySQL 数据库连接管理（连接池 + 日志）"""
from __future__ import annotations
import mysql.connector
from mysql.connector import pooling
from config import logger
from config import DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME

_pool = None


def get_pool() -> pooling.MySQLConnectionPool:
    global _pool
    if _pool is None:
        try:
            _pool = pooling.MySQLConnectionPool(
                pool_name="cs_kf",
                pool_size=5,
                host=DB_HOST,
                port=DB_PORT,
                user=DB_USER,
                password=DB_PASSWORD,
                database=DB_NAME,
            )
            logger.info("MySQL 连接池已创建: %s@%s:%s/%s", DB_USER, DB_HOST, DB_PORT, DB_NAME)
        except mysql.connector.Error as e:
            logger.error("MySQL 连接池创建失败: %s", e)
            raise
    return _pool


def execute(sql: str, params: tuple = ()) -> int:
    """执行 INSERT / UPDATE / DELETE，返回影响行数"""
    conn = get_pool().get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        conn.commit()
        return cursor.rowcount
    finally:
        cursor.close()
        conn.close()


def fetchone(sql: str, params: tuple = ()) -> dict | None:
    """查询单条记录，返回字典"""
    conn = get_pool().get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql, params)
        return cursor.fetchone()
    finally:
        cursor.close()
        conn.close()


def ensure_tables() -> None:
    """启动时自动建表（幂等）"""
    try:
        execute(
            """CREATE TABLE IF NOT EXISTS users (
                id VARCHAR(64) PRIMARY KEY,
                username VARCHAR(64) UNIQUE NOT NULL,
                password VARCHAR(256) NOT NULL,
                role VARCHAR(16) NOT NULL DEFAULT 'user',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        logger.info("数据库表已确认（users）")
    except Exception as e:
        logger.warning("建表失败（MySQL 可能未运行）: %s", e)


def fetchall(sql: str, params: tuple = ()) -> list[dict]:
    """查询多条记录，返回字典列表"""
    conn = get_pool().get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()