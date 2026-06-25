"""
多微信实例并发管理器
每个微信窗口对应一个独立的自动回复线程
支持动态发现新打开的微信窗口
"""
from __future__ import annotations

import time
import threading
from loguru import logger

from core.wechat_win import WeChatWin
from core.wechat_discovery import find_wechat_windows_simple
from ai.headeep_client import HeadeepClient
from ai.context_manager import ContextManager
from safety.rate_limiter import RateLimiter
from safety.text_splitter import TextSplitter
from task.auto_reply import AutoReplyTask


class MultiInstanceManager:
    """多微信实例并发管理器"""

    def __init__(self, config: dict, login_func):
        """
        Args:
            config: 完整配置 dict
            login_func: 登录函数 func(auth_cfg) -> HeadeepClient
                        接收单个 auth 配置，返回已认证的 HeadeepClient
        """
        self.config = config
        self.login_func = login_func
        self._instances: dict[int, dict] = {}  # {hwnd: instance_info}
        self._running = False
        self._threads: dict[int, threading.Thread] = {}
        # 保护 _instances 和 _threads 的并发读写（扫描线程 vs 子实例 finally 清理）
        self._lock = threading.RLock()

        # 多账号配置列表
        self.accounts: list[dict] = config.get("accounts", [])
        if not self.accounts:
            # 兼容旧配置：单个 auth 节
            auth = config.get("auth", {})
            if auth.get("store_id"):
                self.accounts = [auth]

    def start(self):
        """启动多实例监控"""
        self._running = True
        logger.info("多实例管理器启动，配置了 {} 个账号", len(self.accounts))

        while self._running:
            try:
                self._scan_and_start_instances()
            except KeyboardInterrupt:
                logger.info("收到退出信号")
                self._running = False
                break
            except Exception as e:
                logger.error("扫描实例异常: {}", e)

            # 每 30 秒扫描一次新的微信窗口
            time.sleep(30)

    def stop(self):
        """停止所有实例"""
        self._running = False
        with self._lock:
            snapshot = list(self._instances.items())
        for hwnd, info in snapshot:
            task = info.get("task")
            if task:
                task.stop()
        logger.info("多实例管理器已停止")

    def _scan_and_start_instances(self):
        """扫描微信窗口，为每个窗口启动对应的自动回复实例"""
        wechat_windows = find_wechat_windows_simple()

        if not wechat_windows:
            logger.debug("未发现微信窗口")
            return

        logger.info("发现 {} 个微信窗口: {}",
                     len(wechat_windows),
                     [w["label"] for w in wechat_windows])

        # 将微信窗口与账号配置匹配
        for idx, win_info in enumerate(wechat_windows):
            hwnd = win_info["hwnd"]

            # 已经在运行中的实例，跳过
            with self._lock:
                if hwnd in self._instances:
                    continue

            # 获取对应的账号配置（按顺序匹配，多出的微信用第一个账号）
            if idx < len(self.accounts):
                auth_cfg = self.accounts[idx]
            else:
                # 微信比账号多，用最后一个账号
                auth_cfg = self.accounts[-1] if self.accounts else None

            if not auth_cfg:
                logger.warning("微信 {} 无对应账号配置，跳过", win_info["label"])
                continue

            # 启动新实例（在独立线程中）
            self._start_instance(hwnd, win_info, auth_cfg)

    def _start_instance(self, hwnd: int, win_info: dict, auth_cfg: dict):
        """为指定微信窗口启动自动回复实例"""
        label = win_info["label"]

        def run_instance():
            try:
                logger.info("=== 启动实例 [{}] (hwnd={}) ===", label, hwnd)

                # 1. 登录 headeep-server
                client = self.login_func(auth_cfg)
                store_name = client.user_info.get("storeName", "") if client.user_info else ""
                logger.info("[{}] 登录成功 - storeId: {}, 商户: {}",
                             label, client.store_id, store_name)

                # 2. 连接微信
                hid_cfg = self.config.get("hid_input", {})
                if not hid_cfg.get("enabled", True):
                    hid_cfg = None
                wechat = WeChatWin(hwnd=hwnd, label=label, hid_config=hid_cfg)
                if not wechat.connect():
                    logger.error("[{}] 连接微信失败", label)
                    return

                # 3. 初始化组件
                ctx_cfg = self.config["context"]
                # 每个实例使用独立的 SQLite 数据库（避免冲突）
                db_path = ctx_cfg.get("db_path", "./data/conversations.db")
                db_path = db_path.replace(".db", f"_{hwnd}.db")
                context_mgr = ContextManager(
                    db_path=db_path,
                    max_rounds=ctx_cfg.get("max_rounds", 10),
                    expire_seconds=ctx_cfg.get("expire_seconds", 7200),
                )

                rate_limiter = RateLimiter(self.config["safety"])
                safety_cfg = self.config["safety"]
                text_splitter = TextSplitter(
                    typing_speed_min=safety_cfg.get("typing_speed_min", 2.5),
                    typing_speed_max=safety_cfg.get("typing_speed_max", 4.5),
                )

                # 4. 启动自动回复
                task = AutoReplyTask(
                    wechat=wechat,
                    headeep_client=client,
                    context_mgr=context_mgr,
                    rate_limiter=rate_limiter,
                    text_splitter=text_splitter,
                    config=self.config,
                )

                with self._lock:
                    self._instances[hwnd] = {
                        "task": task,
                        "client": client,
                        "wechat": wechat,
                        "label": label,
                        "store_name": store_name,
                    }

                logger.info("[{}] 自动回复已启动 - 商户: {}", label, store_name)
                task.start()  # 阻塞直到 stop() 被调用

            except Exception as e:
                logger.error("[{}] 实例运行异常: {}", label, e)
            finally:
                # 清理
                with self._lock:
                    info = self._instances.pop(hwnd, None)
                if info:
                    client = info.get("client")
                    if client:
                        try:
                            client.close()
                        except Exception:
                            pass
                logger.info("[{}] 实例已退出", label)

        # 在独立线程中运行
        thread = threading.Thread(
            target=run_instance,
            name=f"wx-{label}",
            daemon=True,
        )
        thread.start()
        with self._lock:
            self._threads[hwnd] = thread
        logger.info("[{}] 线程已启动", label)

    def get_status(self) -> list[dict]:
        """获取所有实例状态"""
        with self._lock:
            snapshot_instances = list(self._instances.items())
            snapshot_threads = dict(self._threads)
        result = []
        for hwnd, info in snapshot_instances:
            t = snapshot_threads.get(hwnd)
            result.append({
                "hwnd": hwnd,
                "label": info.get("label", ""),
                "store_name": info.get("store_name", ""),
                "running": t is not None and t.is_alive(),
            })
        return result
