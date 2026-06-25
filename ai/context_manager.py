"""
对话上下文管理模块
使用 SQLite 本地持久化存储对话历史，支持多轮对话上下文携带
"""
from __future__ import annotations

import sqlite3
import time
from loguru import logger


class ContextManager:
    """对话上下文管理器"""

    def __init__(self, db_path: str, max_rounds: int = 10, expire_seconds: int = 7200):
        self.db_path = db_path
        self.max_rounds = max_rounds
        self.expire_seconds = expire_seconds
        self._init_db()

    def _init_db(self):
        """初始化数据库表"""
        import os
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)

        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                friend_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp REAL NOT NULL
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_friend_time
            ON conversations(friend_id, timestamp)
        """)
        conn.commit()
        conn.close()
        logger.info("对话上下文数据库初始化: {}", self.db_path)

    def add_message(self, friend_id: str, role: str, content: str):
        """
        添加一条对话记录

        Args:
            friend_id: 好友标识（昵称或wxid）
            role: "user" 或 "assistant"
            content: 消息内容
        """
        conn = sqlite3.connect(self.db_path)
        conn.execute(
            "INSERT INTO conversations (friend_id, role, content, timestamp) VALUES (?, ?, ?, ?)",
            (friend_id, role, content, time.time())
        )
        conn.commit()
        conn.close()
        logger.debug("记录对话: {} [{}] {}", friend_id, role, content[:50])

    def get_context(self, friend_id: str) -> list[dict]:
        """
        获取与某好友的最近 N 轮对话上下文

        Args:
            friend_id: 好友标识

        Returns:
            [{"role": "user/assistant", "content": "..."}]
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute(
            """
            SELECT role, content, timestamp FROM conversations
            WHERE friend_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (friend_id, self.max_rounds * 2)  # 每轮包含 user + assistant
        )
        rows = cursor.fetchall()
        conn.close()

        if not rows:
            return []

        # 检查是否过期（最后一条消息的时间）
        latest_time = rows[0][2]
        if time.time() - latest_time > self.expire_seconds:
            logger.info("对话上下文已过期 ({}h), 清空: {}", round((time.time() - latest_time) / 3600, 1), friend_id)
            return []

        # 反转为时间正序
        context = [{"role": r[0], "content": r[1]} for r in reversed(rows)]
        return context

    def clear(self, friend_id: str):
        """清空某好友的对话上下文"""
        conn = sqlite3.connect(self.db_path)
        conn.execute("DELETE FROM conversations WHERE friend_id = ?", (friend_id,))
        conn.commit()
        conn.close()
        logger.info("清空对话上下文: {}", friend_id)

    def clear_expired(self):
        """清理所有过期的对话记录"""
        cutoff = time.time() - self.expire_seconds
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute("DELETE FROM conversations WHERE timestamp < ?", (cutoff,))
        deleted = cursor.rowcount
        conn.commit()
        conn.close()
        if deleted > 0:
            logger.info("清理过期对话记录: {} 条", deleted)
