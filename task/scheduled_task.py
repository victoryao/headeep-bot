"""
定时任务调度模块
基于 APScheduler 实现定时群发、定时触发回复

支持的任务类型：
1. 定时发送消息给指定联系人
2. 定时群发（给所有好友 / 指定列表）
3. 定时触发自动回复（周期性的）
4. 一次性定时任务
5. Cron 表达式任务（每天/每周/自定义）

配置示例（settings.yaml）：
    scheduler:
      enabled: true
      tasks:
        - name: "早安问候"
          type: "send"           # send(发消息) / push(群发)
          cron: "0 8 * * *"      # 每天8点
          contacts: ["张三", "李四"]
          message: "早上好呀~"

        - name: "周末活动推送"
          type: "push"
          cron: "0 10 * * 6"     # 每周六上午10点
          message: "周末有活动哦~"
          rewrite: true          # 是否AI改写

        - name: "5分钟后提醒"
          type: "send"
          once: "2025-06-01 15:00:00"  # 一次性任务
          contacts: ["王五"]
          message: "该开会了"
"""
from __future__ import annotations

import time
import threading
from datetime import datetime
from typing import Optional
from loguru import logger

try:
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger
    from apscheduler.triggers.date import DateTrigger
    HAS_APSCHEDULER = True
except ImportError:
    HAS_APSCHEDULER = False
    logger.warning("apscheduler 未安装，定时任务不可用，请运行: pip install apscheduler")


class ScheduledTask:
    """单个定时任务的配置"""

    def __init__(self, config: dict):
        self.name: str = config.get("name", "未命名任务")
        self.task_type: str = config.get("type", "send")  # send / push
        self.cron: str = config.get("cron", "")           # cron 表达式
        self.once: str = config.get("once", "")            # 一次性执行时间
        self.contacts: list[str] = config.get("contacts", [])
        self.message: str = config.get("message", "")
        self.rewrite: bool = config.get("rewrite", False)  # 是否AI改写
        self.enabled: bool = config.get("enabled", True)

    def is_valid(self) -> bool:
        """任务配置是否有效"""
        if not self.message:
            return False
        if not self.cron and not self.once:
            return False
        if self.task_type == "send" and not self.contacts:
            return False
        return True


class TaskScheduler:
    """定时任务调度器"""

    def __init__(self, wechat, headeep_client, text_splitter, config: dict):
        """
        Args:
            wechat: WeChatWin 实例
            headeep_client: HeadeepClient 实例
            text_splitter: TextSplitter 实例
            config: 完整配置 dict
        """
        if not HAS_APSCHEDULER:
            raise RuntimeError("apscheduler 未安装，请运行: pip install apscheduler")

        self.wechat = wechat
        self.client = headeep_client
        self.splitter = text_splitter
        self.config = config

        # APScheduler 后台调度器
        self._scheduler = BackgroundScheduler(
            job_defaults={
                "coalesce": True,       # 错过的任务合并为一次执行
                "max_instances": 1,     # 同一任务最多1个实例运行
                "misfire_grace_time": 60,  # 错过60秒内仍执行
            }
        )
        self._running = False

        # 任务记录
        self._task_count = 0
        self._executed_count = 0

    def start(self):
        """启动调度器"""
        if self._running:
            return

        self._scheduler.start()
        self._running = True
        logger.info("定时任务调度器已启动")

        # 加载配置中的定时任务
        self._load_tasks_from_config()

    def stop(self):
        """停止调度器"""
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)
        self._running = False
        logger.info("定时任务调度器已停止（共执行 {} 次）", self._executed_count)

    def _load_tasks_from_config(self):
        """从配置中加载定时任务"""
        scheduler_cfg = self.config.get("scheduler", {})
        if not scheduler_cfg.get("enabled", False):
            logger.info("定时任务未启用（scheduler.enabled=false）")
            return

        tasks_cfg = scheduler_cfg.get("tasks", [])
        if not tasks_cfg:
            logger.info("未配置定时任务")
            return

        for task_cfg in tasks_cfg:
            task = ScheduledTask(task_cfg)
            if not task.is_valid():
                logger.warning("任务配置无效，跳过: {}", task.name)
                continue
            if not task.enabled:
                logger.info("任务已禁用，跳过: {}", task.name)
                continue

            self._add_task(task)

    def _add_task(self, task: ScheduledTask):
        """添加一个定时任务到调度器"""
        try:
            if task.once:
                # 一次性任务
                run_date = datetime.strptime(task.once, "%Y-%m-%d %H:%M:%S")
                trigger = DateTrigger(run_date=run_date)
                logger.info("添加一次性任务: {} -> 执行时间: {}", task.name, task.once)
            else:
                # Cron 周期任务
                trigger = CronTrigger.from_crontab(task.cron)
                logger.info("添加周期任务: {} -> cron: {}", task.name, task.cron)

            # 根据任务类型选择执行函数
            if task.task_type == "send":
                callback = self._make_send_callback(task)
            elif task.task_type == "push":
                callback = self._make_push_callback(task)
            else:
                logger.warning("未知任务类型: {}", task.task_type)
                return

            job = self._scheduler.add_job(
                callback,
                trigger=trigger,
                id=f"task_{self._task_count}_{task.name}",
                name=task.name,
                replace_existing=True,
            )

            self._task_count += 1
            logger.info("任务已注册: {} (job_id={})", task.name, job.id)

        except Exception as e:
            logger.error("添加任务失败 [{}]: {}", task.name, e)

    def _make_send_callback(self, task: ScheduledTask):
        """创建「发送消息给指定联系人」的回调函数"""
        def callback():
            logger.info("=== 定时任务触发: {} (发送给{}人) ===", task.name, len(task.contacts))
            self._executed_count += 1

            for contact in task.contacts:
                message = task.message

                # 如果需要AI改写
                if task.rewrite:
                    message = self.client.rewrite(task.message, friend_name=contact)
                    if not message:
                        message = task.message

                # 精确搜索联系人并发送
                ok = self.wechat.search_and_send_message(contact, message)
                if ok:
                    logger.info("定时发送成功: {} -> {}", task.name, contact)
                else:
                    logger.error("定时发送失败: {} -> {}", task.name, contact)

                # 发送间隔
                time.sleep(3)

            logger.info("=== 定时任务完成: {} ===", task.name)
        return callback

    def _make_push_callback(self, task: ScheduledTask):
        """创建「群发推送」的回调函数"""
        def callback():
            logger.info("=== 定时群发触发: {} ===", task.name)
            self._executed_count += 1

            contacts = task.contacts if task.contacts else None

            # 获取好友列表
            if contacts is None:
                contacts = self.wechat.get_friend_list()

            if not contacts:
                logger.warning("群发列表为空，跳过: {}", task.name)
                return

            success = 0
            fail = 0

            for i, contact in enumerate(contacts):
                message = task.message
                if task.rewrite:
                    message = self.client.rewrite(task.message, friend_name=contact)
                    if not message:
                        message = task.message

                ok = self.wechat.search_and_send_message(contact, message)
                if ok:
                    success += 1
                else:
                    fail += 1

                # 群发间隔（更长一些）
                if i < len(contacts) - 1:
                    time.sleep(5)

            logger.info("=== 定时群发完成: {} - 成功{}, 失败{} ===",
                        task.name, success, fail)
        return callback

    # ========== 动态添加任务 ==========

    def add_send_task(self, name: str, contacts: list[str], message: str,
                      cron: str = "", once: str = "", rewrite: bool = False) -> bool:
        """
        动态添加发送任务

        Args:
            name: 任务名称
            contacts: 联系人列表
            message: 消息内容
            cron: cron 表达式（周期任务）
            once: 执行时间字符串（一次性任务）
            rewrite: 是否AI改写

        Returns:
            是否添加成功
        """
        task = ScheduledTask({
            "name": name,
            "type": "send",
            "contacts": contacts,
            "message": message,
            "cron": cron,
            "once": once,
            "rewrite": rewrite,
        })
        if not task.is_valid():
            logger.error("任务配置无效: {}", name)
            return False
        self._add_task(task)
        return True

    def add_push_task(self, name: str, message: str,
                      cron: str = "", once: str = "",
                      contacts: list[str] | None = None, rewrite: bool = True) -> bool:
        """
        动态添加群发任务

        Args:
            name: 任务名称
            message: 消息内容
            cron: cron 表达式
            once: 执行时间字符串
            contacts: 指定联系人列表（None=全部好友）
            rewrite: 是否AI改写

        Returns:
            是否添加成功
        """
        task = ScheduledTask({
            "name": name,
            "type": "push",
            "contacts": contacts or [],
            "message": message,
            "cron": cron,
            "once": once,
            "rewrite": rewrite,
        })
        if not task.is_valid():
            logger.error("任务配置无效: {}", name)
            return False
        self._add_task(task)
        return True

    def get_jobs(self) -> list[dict]:
        """获取所有已注册的任务"""
        jobs = []
        for job in self._scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run": str(job.next_run_time) if job.next_run_time else "无",
                "trigger": str(job.trigger),
            })
        return jobs

    def remove_job(self, job_id: str) -> bool:
        """删除指定任务"""
        try:
            self._scheduler.remove_job(job_id)
            logger.info("任务已删除: {}", job_id)
            return True
        except Exception as e:
            logger.error("删除任务失败 [{}]: {}", job_id, e)
            return False

    def run_once_now(self, task_name: str, contacts: list[str], message: str, rewrite: bool = False):
        """
        立即执行一次发送（不注册为定时任务）

        Args:
            task_name: 任务名称（仅用于日志）
            contacts: 联系人列表
            message: 消息内容
            rewrite: 是否AI改写
        """
        logger.info("立即执行: {} ({}人)", task_name, len(contacts))

        for contact in contacts:
            text = message
            if rewrite:
                text = self.client.rewrite(message, friend_name=contact)
                if not text:
                    text = message

            ok = self.wechat.search_and_send_message(contact, text)
            status = "成功" if ok else "失败"
            logger.info("{} -> {}: {}", contact, task_name, status)
            time.sleep(3)

