"""
任务持久化存储
基于 SQLite 实现任务和回复策略的本地存储
"""
from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime
from typing import Optional
from loguru import logger


class TaskStore:
    """SQLite 任务存储"""

    def __init__(self, db_path: str = "data/tasks.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._conn: Optional[sqlite3.Connection] = None
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA journal_mode=WAL")
        return self._conn

    def _init_db(self):
        conn = self._get_conn()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                status TEXT DEFAULT 'active',
                config TEXT NOT NULL DEFAULT '{}',
                ai_analysis INTEGER DEFAULT 0,
                created_at TEXT,
                updated_at TEXT
            );

            CREATE TABLE IF NOT EXISTS reply_strategy (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                blacklist_enabled INTEGER DEFAULT 0,
                blacklist_contacts TEXT DEFAULT '[]',
                whitelist_enabled INTEGER DEFAULT 0,
                whitelist_contacts TEXT DEFAULT '[]',
                group_reply_mode INTEGER DEFAULT 0,
                manual_intervention INTEGER DEFAULT 0,
                intervention_rules TEXT DEFAULT '{}'
            );

            INSERT OR IGNORE INTO reply_strategy (id) VALUES (1);
        """)
        conn.commit()
        logger.info("任务数据库已初始化: {}", self.db_path)

    # ========== 任务 CRUD ==========

    def list_tasks(self, task_type: str = "") -> list[dict]:
        conn = self._get_conn()
        if task_type:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE type = ? ORDER BY created_at DESC", (task_type,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM tasks ORDER BY created_at DESC"
            ).fetchall()
        return [self._row_to_task(r) for r in rows]

    def get_task(self, task_id: str) -> Optional[dict]:
        conn = self._get_conn()
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return self._row_to_task(row) if row else None

    def create_task(self, name: str, task_type: str, config: dict, ai_analysis: bool = False) -> dict:
        task_id = str(uuid.uuid4())[:8]
        now = datetime.now().isoformat()
        conn = self._get_conn()
        conn.execute(
            """INSERT INTO tasks (id, name, type, status, config, ai_analysis, created_at, updated_at)
               VALUES (?, ?, ?, 'active', ?, ?, ?, ?)""",
            (task_id, name, task_type, json.dumps(config, ensure_ascii=False),
             1 if ai_analysis else 0, now, now)
        )
        conn.commit()
        logger.info("创建任务: {} ({}) - {}", name, task_type, task_id)
        return self.get_task(task_id)

    def update_task(self, task_id: str, **kwargs) -> Optional[dict]:
        task = self.get_task(task_id)
        if not task:
            return None

        allowed = {"name", "status", "config", "ai_analysis"}
        updates = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
        if not updates:
            return task

        if "config" in updates and isinstance(updates["config"], dict):
            updates["config"] = json.dumps(updates["config"], ensure_ascii=False)
        if "ai_analysis" in updates:
            updates["ai_analysis"] = 1 if updates["ai_analysis"] else 0

        updates["updated_at"] = datetime.now().isoformat()
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [task_id]

        conn = self._get_conn()
        conn.execute(f"UPDATE tasks SET {set_clause} WHERE id = ?", values)
        conn.commit()
        logger.info("更新任务: {} - {}", task_id, list(updates.keys()))
        return self.get_task(task_id)

    def delete_task(self, task_id: str) -> bool:
        conn = self._get_conn()
        cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()
        if cursor.rowcount > 0:
            logger.info("删除任务: {}", task_id)
            return True
        return False

    def toggle_task(self, task_id: str) -> Optional[dict]:
        task = self.get_task(task_id)
        if not task:
            return None
        new_status = "paused" if task["status"] == "active" else "active"
        return self.update_task(task_id, status=new_status)

    # ========== 回复策略 ==========

    def get_reply_strategy(self) -> dict:
        conn = self._get_conn()
        row = conn.execute("SELECT * FROM reply_strategy WHERE id = 1").fetchone()
        if not row:
            return self._default_strategy()
        return {
            "blacklist_enabled": bool(row["blacklist_enabled"]),
            "blacklist_contacts": json.loads(row["blacklist_contacts"]),
            "whitelist_enabled": bool(row["whitelist_enabled"]),
            "whitelist_contacts": json.loads(row["whitelist_contacts"]),
            "group_reply_mode": bool(row["group_reply_mode"]),
            "manual_intervention": bool(row["manual_intervention"]),
            "intervention_rules": json.loads(row["intervention_rules"]),
        }

    def update_reply_strategy(self, data: dict) -> dict:
        conn = self._get_conn()
        strategy = self.get_reply_strategy()
        strategy.update(data)

        conn.execute("""
            UPDATE reply_strategy SET
                blacklist_enabled = ?,
                blacklist_contacts = ?,
                whitelist_enabled = ?,
                whitelist_contacts = ?,
                group_reply_mode = ?,
                manual_intervention = ?,
                intervention_rules = ?
            WHERE id = 1
        """, (
            1 if strategy["blacklist_enabled"] else 0,
            json.dumps(strategy["blacklist_contacts"], ensure_ascii=False),
            1 if strategy["whitelist_enabled"] else 0,
            json.dumps(strategy["whitelist_contacts"], ensure_ascii=False),
            1 if strategy["group_reply_mode"] else 0,
            1 if strategy["manual_intervention"] else 0,
            json.dumps(strategy["intervention_rules"], ensure_ascii=False),
        ))
        conn.commit()
        logger.info("更新回复策略")
        return strategy

    # ========== 辅助方法 ==========

    @staticmethod
    def _row_to_task(row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "name": row["name"],
            "type": row["type"],
            "status": row["status"],
            "config": json.loads(row["config"]),
            "ai_analysis": bool(row["ai_analysis"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    @staticmethod
    def _default_strategy() -> dict:
        return {
            "blacklist_enabled": False,
            "blacklist_contacts": [],
            "whitelist_enabled": False,
            "whitelist_contacts": [],
            "group_reply_mode": False,
            "manual_intervention": False,
            "intervention_rules": {},
        }

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None
