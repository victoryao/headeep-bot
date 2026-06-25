"""
任务执行桥接层
将数据库中配置的任务映射到 bot 的实际执行模块
"""
from __future__ import annotations

import threading
import time
from loguru import logger

from api.server import get_bot_ctx


class TaskExecutor:
    """任务执行桥接器"""

    def __init__(self):
        self._running = False

    def execute_now(self, task: dict):
        """
        立即执行一次任务（在独立线程中）

        Args:
            task: 任务 dict（包含 id, name, type, config 等）
        """
        task_type = task.get("type", "")
        task_name = task.get("name", "")
        config = task.get("config", {})

        logger.info("执行任务: {} ({}) - {}", task_name, task_type, task.get("id"))

        if task_type == "specific":
            # 特定任务：发送给指定联系人
            thread = threading.Thread(
                target=self._execute_specific_task,
                args=(task_name, config),
                name=f"exec-{task.get('id', 'task')}",
                daemon=True,
            )
            thread.start()

        elif task_type == "long_term":
            # 长期任务：更新自动回复的配置
            self._apply_long_term_config(task_name, config)

        elif task_type == "proactive":
            # 主动智能：触发一次主动分析
            logger.info("主动智能分析触发: {}", task_name)

    def _execute_specific_task(self, task_name: str, config: dict):
        """执行特定任务（定时发送/群发）"""
        ctx = get_bot_ctx()
        wechat = ctx.get("wechat")
        client = ctx.get("client")

        if not wechat or not wechat.is_connected():
            logger.error("微信未连接，无法执行任务: {}", task_name)
            return

        contacts = config.get("contacts", [])
        message = config.get("message", "")
        enable_rewrite = config.get("rewrite", False)

        if not contacts or not message:
            logger.warning("任务配置不完整: {} (contacts={}, message={})",
                           task_name, len(contacts), bool(message))
            return

        logger.info("开始执行特定任务: {} -> {} 人", task_name, len(contacts))

        success = 0
        fail = 0

        for i, contact in enumerate(contacts):
            text = message
            if enable_rewrite and client:
                rewritten = client.rewrite(message, friend_name=contact)
                if rewritten:
                    text = rewritten

            ok = wechat.search_and_send_message(contact, text)
            if ok:
                success += 1
            else:
                fail += 1

            # 发送间隔
            if i < len(contacts) - 1:
                time.sleep(3)

        logger.info("特定任务完成: {} - 成功={}, 失败={}", task_name, success, fail)

    def _apply_long_term_config(self, task_name: str, config: dict):
        """应用长期任务配置到自动回复"""
        ctx = get_bot_ctx()

        # 长期任务的配置会影响 auto_reply 的行为
        # 例如：系统提示词、知识库范围、回复风格等
        long_term_config = {
            "system_prompt": config.get("system_prompt", ""),
            "knowledge_scope": config.get("knowledge_scope", "all"),
            "reply_style": config.get("reply_style", "natural"),
        }

        ctx["long_term_config"] = long_term_config
        logger.info("长期任务配置已应用: {} - {}", task_name, list(config.keys()))

    def check_reply_allowed(self, session_name: str, sender: str = "") -> bool:
        """
        根据回复策略判断是否允许回复

        Args:
            session_name: 会话名称
            sender: 发送者名称

        Returns:
            是否允许回复
        """
        ctx = get_bot_ctx()
        strategy = ctx.get("reply_strategy", {})

        # 黑名单检查
        if strategy.get("blacklist_enabled"):
            blacklist = strategy.get("blacklist_contacts", [])
            if session_name in blacklist or sender in blacklist:
                logger.debug("黑名单拦截: {}", session_name)
                return False

        # 白名单检查
        if strategy.get("whitelist_enabled"):
            whitelist = strategy.get("whitelist_contacts", [])
            if session_name not in whitelist and sender not in whitelist:
                logger.debug("白名单拦截: {}", session_name)
                return False

        return True

    def is_group_reply_allowed(self) -> bool:
        """检查群回复模式"""
        ctx = get_bot_ctx()
        strategy = ctx.get("reply_strategy", {})
        # group_reply_mode=True 表示仅响应 @消息
        return not strategy.get("group_reply_mode", False)
