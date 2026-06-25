"""
批量好友推送任务
遍历微信好友列表，逐条发送个性化消息
"""
from __future__ import annotations

from loguru import logger


class BatchPushTask:
    """批量好友推送任务"""

    def __init__(self, wechat, headeep_client, rate_limiter, text_splitter, config: dict):
        """
        Args:
            wechat: WeChatWin 实例
            headeep_client: HeadeepClient 实例
            rate_limiter: RateLimiter 实例
            text_splitter: TextSplitter 实例
            config: 完整配置 dict
        """
        self.wechat = wechat
        self.client = headeep_client
        self.limiter = rate_limiter
        self.splitter = text_splitter
        self.config = config

    def run(self, base_text: str, friend_list: list[str] | None = None, enable_rewrite: bool = True):
        """
        执行批量推送

        Args:
            base_text: 基础推送文案
            friend_list: 指定好友列表，None 表示全部好友
            enable_rewrite: 是否启用 AI 话术改写
        """
        # 1. 前置风控检查
        can_push, reason = self.limiter.check_can_push()
        if not can_push:
            logger.warning("批量推送被拦截: {}", reason)
            return

        # 2. 获取好友列表
        if friend_list is None:
            friend_list = self.wechat.get_friend_list()

        if not friend_list:
            logger.warning("好友列表为空，无法推送")
            return

        total = len(friend_list)
        logger.info("开始批量推送: {} 人, 基础文案: {}", total, base_text[:50])

        # 3. 逐个推送
        success_count = 0
        fail_count = 0
        skip_count = 0

        for i, friend_name in enumerate(friend_list):
            logger.info("推送进度 [{}/{}]: {}", i + 1, total, friend_name)

            # 风控检查
            can_push, reason = self.limiter.check_can_push()
            if not can_push:
                logger.warning("推送中止 [{}]: {}", friend_name, reason)
                skip_count += total - i
                break

            # 发送单条
            ok = self._push_single(friend_name, base_text, enable_rewrite)
            if ok:
                success_count += 1
                self.limiter.record_push()
            else:
                fail_count += 1

            # 批量休眠检查
            self.limiter.check_batch_rest()

            # 推送间隔等待
            self.limiter.wait_for_push()

        logger.info(
            "批量推送完成: 成功={}, 失败={}, 跳过={}, 总计={}",
            success_count, fail_count, skip_count, total
        )

    def _push_single(self, friend_name: str, base_text: str, enable_rewrite: bool) -> bool:
        """
        向单个好友推送消息

        Args:
            friend_name: 好友昵称
            base_text: 基础文案
            enable_rewrite: 是否 AI 改写

        Returns:
            是否发送成功
        """
        # 1. 打开会话
        if not self.wechat.open_session(friend_name):
            logger.warning("无法打开会话: {}", friend_name)
            return False

        # 2. 生成/改写文案
        if enable_rewrite:
            text = self.client.rewrite(base_text, friend_name=friend_name)
        else:
            text = base_text

        if not text:
            logger.warning("文案生成失败: {}", friend_name)
            return False

        # 3. 分段发送
        success = self.splitter.send_with_typing(text, self.wechat.send_message)

        if success:
            logger.info("推送成功 [{}]: {}", friend_name, text[:50])
        else:
            logger.error("推送失败: {}", friend_name)

        return success
