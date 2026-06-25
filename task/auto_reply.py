"""
自动回复任务
循环监听未读消息，调用 headeep-server 生成 AI 回复并自动发送

核心改进：
1. 消息去重：已回复消息的指纹跟踪，避免同一消息被重复回复
2. 群消息过滤：只回复私聊，跳过群聊消息
3. 新消息判断：确认对方发的消息在我们上次回复之后
4. 拟人化延迟：消息到达即计时，AI 调用时间算入“思考时间”
5. 消息聚合：对方连发多条消息/图片时，等发完再一次性回复
"""
from __future__ import annotations

import json
import os
import time
import random
import hashlib
import threading
from loguru import logger


class AutoReplyTask:
    """自动回复主任务"""

    def __init__(self, wechat, headeep_client, context_mgr, rate_limiter, text_splitter, config: dict):
        """
        Args:
            wechat: WeChatWin 实例
            headeep_client: HeadeepClient 实例
            context_mgr: ContextManager 实例
            rate_limiter: RateLimiter 实例
            text_splitter: TextSplitter 实例
            config: 完整配置 dict
        """
        self.wechat = wechat
        self.client = headeep_client
        self.context = context_mgr
        self.limiter = rate_limiter
        self.splitter = text_splitter
        self.system_prompt = config.get("ai_persona", "")
        self._running = False
        self._paused = True  # Start paused; user activates via GUI toggle

        # Callbacks: list of callable(session_name, user_msg, ai_reply)
        self._on_reply_callbacks: list = []

        # Log callbacks: list of callable(level, message)
        self._on_log_callbacks: list = []

        # 消息去重：{session_name: 已回复的消息指纹}
        self._replied_fingerprints: dict[str, str] = {}
        # ★ 消息数量水印：{session_name: 回复时的消息总数}（抵御OCR汉字误读）
        self._replied_msg_count: dict[str, int] = {}
        # ★ 回复时间戳：{session_name: 最后一次回复时间}
        self._reply_timestamps: dict[str, float] = {}
        # ★ 已知对方消息内容集合：{session_name: set(str)}
        # 用于区分“OCR数量波动读到旧消息”和“真正的新消息”
        self._known_other_contents: dict[str, set[str]] = {}

        # 统计
        self._total_replied = 0
        self._total_skipped = 0

        # 消息聚合配置
        burst_cfg = config.get("message_burst", {})
        self._burst_quiet_period = burst_cfg.get("quiet_period", 8)
        self._burst_max_wait = burst_cfg.get("max_wait", 30)
        self._burst_poll_interval = burst_cfg.get("poll_interval", 2)
        self._burst_max_images = burst_cfg.get("max_images", 5)
        # I12: 单次主循环最多处理几个会话（从配置读取，避免硬编码）
        self._max_replies_per_cycle = burst_cfg.get("max_replies_per_cycle", 3)

        # I2: 回复对象过滤（白名单 / 黑名单 / 关键字 skip / 群聊门槛）
        filter_cfg = config.get("reply_filter", {}) or {}
        self._whitelist = set(filter_cfg.get("whitelist", []) or [])
        self._blacklist = set(filter_cfg.get("blacklist", []) or [])
        default_skip = [
            "文件传输助手", "订阅号", "公众号", "服务号", "服务通知",
            "腾讯新闻", "微信运动", "微信支付", "群通知",
            "微信团队", "微信助手", "微信支付商户", "系统消息",
        ]
        self._skip_patterns = filter_cfg.get("skip_patterns") or default_skip
        # 视觉模式 sender 字段为空，门槛 2 在 wxauto 模式更敏感；视觉模式自动跳过
        self._group_sender_threshold = int(filter_cfg.get("group_sender_threshold", 2))

        # I1: 自动回复状态持久化（去重指纹 / 已知消息集 / 回复时间戳）
        state_cfg = config.get("auto_reply_state", {}) or {}
        self._state_enabled = bool(state_cfg.get("enabled", True))
        self._state_path = state_cfg.get("state_path", "./data/auto_reply_state.json")
        self._max_known_per_session = int(state_cfg.get("max_known_per_session", 200))
        self._state_lock = threading.Lock()
        self._load_state()

        # I14: 登录弹窗 OCR 检查缓存（避免每个会话循环都跑全屏 OCR）
        self._dialog_check_cache_ts: float = 0.0
        self._dialog_check_cache_val: bool = False
        self._dialog_check_ttl: float = 2.0

    def start(self):
        """启动自动回复循环"""
        self._running = True
        logger.info("自动回复任务已启动（等待用户开启监控开关）")

        # Startup grace period: let WeChat fully load before interacting
        grace_period = int(random.uniform(2, 5))
        logger.info("等待 {}s 让微信完全加载...", grace_period)
        for i in range(grace_period, 0, -1):
            if not self._running:
                return
            time.sleep(1)
        logger.info("微信加载等待完成，开始监听消息")

        while self._running:
            # Check if monitoring is paused by user
            if self._paused:
                time.sleep(1)
                continue

            try:
                # Check if WeChat is still running
                if not self.wechat.is_connected():
                    logger.warning("微信已关闭，暂停自动回复，等待微信重新打开...")
                    self._wait_for_wechat()
                    if not self._running:
                        break
                    logger.info("微信已重新打开，恢复自动回复")
                    # Refresh window reference after WeChat reopens
                    if hasattr(self.wechat, '_vision') and self.wechat._vision:
                        self.wechat._vision._refresh_window()
                    # Give WeChat time to fully load before interacting
                    time.sleep(random.uniform(3, 5))

                # Check for login dialog before processing any messages
                if self._check_login_dialog():
                    logger.error("检测到'该账号已登录'对话框！停止自动回复，请人工登录后重启")
                    self._running = False
                    break

                self._process_unread()
            except KeyboardInterrupt:
                logger.info("收到退出信号，停止自动回复")
                self._running = False
                break
            except Exception as e:
                logger.error("自动回复循环异常: {}", e)
                # On repeated errors (e.g. invalid window handle), pause longer
                time.sleep(random.uniform(10, 20))

            # 轮询间隔 1-3 秒
            time.sleep(random.uniform(1, 3))

    def pause(self):
        """Pause monitoring (user toggled off)."""
        self._paused = True
        logger.info("自动回复监控已暂停")

    def resume(self):
        """Resume monitoring (user toggled on)."""
        self._running = True
        self._paused = False
        logger.info("自动回复监控已恢复")

    @property
    def is_monitoring(self) -> bool:
        """Return True if actively monitoring (running and not paused)."""
        return self._running and not self._paused

    def register_reply_callback(self, callback):
        """Register a callback(session_name, user_msg, ai_reply) for each successful reply."""
        self._on_reply_callbacks.append(callback)

    def register_log_callback(self, callback):
        """Register a callback(level, message) for log messages."""
        self._on_log_callbacks.append(callback)

    def _emit_log(self, level: str, message: str):
        """Emit a log message to all registered callbacks."""
        for cb in self._on_log_callbacks:
            try:
                cb(level, message)
            except Exception:
                pass

    def set_client(self, headeep_client):
        """Update the headeep client (e.g. after GUI login)."""
        self.client = headeep_client
        logger.info("自动回复任务已更新 headeep 客户端")

    def start_if_ready(self):
        """Start the auto-reply loop in a background thread if not already running."""
        import threading
        if self._running:
            return
        self._running = True
        t = threading.Thread(target=self.start, name="auto-reply", daemon=True)
        t.start()
        logger.info("自动回复已在后台启动")

    def stop(self):
        """停止自动回复"""
        self._running = False
        # I1: 停止前再存一次状态，避免最近一次"已知消息更新"丢失
        try:
            self._save_state()
        except Exception:
            pass
        logger.info("自动回复任务已停止（已回复 {} 条，跳过 {} 条）",
                     self._total_replied, self._total_skipped)

    # ── I1: 状态持久化 ────────────────────────────────────
    def _load_state(self):
        """从 JSON 加载去重/冷却/已知消息集状态。缺失或失败时静默用空状态。"""
        if not self._state_enabled:
            return
        if not os.path.exists(self._state_path):
            return
        try:
            with open(self._state_path, "r", encoding="utf-8") as f:
                state = json.load(f)
            known_raw = state.get("known", {}) or {}
            # set 不能 JSON 序列化，落盘时是 list
            self._known_other_contents = {k: set(v) for k, v in known_raw.items() if isinstance(v, list)}
            self._replied_fingerprints = dict(state.get("replied_fp", {}) or {})
            self._reply_timestamps = dict(state.get("reply_ts", {}) or {})
            logger.info("已加载自动回复状态：{} 个会话",
                         len(self._known_other_contents))
        except Exception as e:
            logger.warning("加载自动回复状态失败: {}（继续以空状态运行）", e)

    def _save_state(self):
        """原子写入状态。每个会话的 known 集合按上限裁剪，避免无限增长。"""
        if not self._state_enabled:
            return
        try:
            os.makedirs(os.path.dirname(self._state_path) or ".", exist_ok=True)
            with self._state_lock:
                # 裁剪每个会话的 known 集合（set 无序，超限时随机丢弃尾部）
                known_serial = {}
                for sess, ks in self._known_other_contents.items():
                    if len(ks) > self._max_known_per_session:
                        ks_list = list(ks)[-self._max_known_per_session:]
                    else:
                        ks_list = list(ks)
                    known_serial[sess] = ks_list
                state = {
                    "known": known_serial,
                    "replied_fp": self._replied_fingerprints,
                    "reply_ts": self._reply_timestamps,
                    "saved_at": time.time(),
                }
                tmp = self._state_path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(state, f, ensure_ascii=False)
                os.replace(tmp, self._state_path)
        except Exception as e:
            logger.warning("保存自动回复状态失败: {}", e)

    def _wait_for_wechat(self, check_interval: int = 5):
        """
        等待微信重新打开。每 check_interval 秒检查一次。
        如果用户停止 bot，则立即返回。
        """
        while self._running:
            time.sleep(check_interval)
            if self.wechat.is_connected():
                return
            # Also check via pygetwindow in case vision backend lost the window
            if hasattr(self.wechat, '_vision') and self.wechat._vision:
                if self.wechat._vision._refresh_window():
                    return

    def _check_login_dialog(self) -> bool:
        """
        Passively check if the '该账号已登录' dialog is present.
        Does NOT activate the window or click anything.
        Returns True if dialog is detected.

        I14: 短期缓存负结果。每次未读会话循环中可能调用多次，
             整窗口 OCR 200-300ms 一次开销不小；正结果不缓存（要立即停止）。
        """
        # 缓存命中：上次结果是 False 且未超过 TTL
        now = time.time()
        if (not self._dialog_check_cache_val
                and now - self._dialog_check_cache_ts < self._dialog_check_ttl):
            return False

        result = self._check_login_dialog_uncached()
        self._dialog_check_cache_ts = now
        self._dialog_check_cache_val = result
        return result

    def _check_login_dialog_uncached(self) -> bool:
        """OCR-based check (no cache). Called by _check_login_dialog()."""
        if not hasattr(self.wechat, '_vision') or not self.wechat._vision:
            return False
        vision = self.wechat._vision
        if not vision._window:
            return False
        try:
            left, top, w, h = vision._get_window_rect()
            img = vision._screenshot_region(left, top, w, h)
            if not (hasattr(vision, '_ocr') and vision._ocr):
                return False
            result, _ = vision._ocr(img)
            if not result:
                return False
            for r in result:
                text = r[1].strip()
                if '该账号已登录' in text or '账号已登录' in text:
                    return True
            return False
        except Exception:
            return False

    def _process_unread(self):
        """处理所有未读会话"""
        # Check for login dialog passively (no window activation)
        # If dialog is detected, STOP the entire task - WeChat has been kicked offline
        if self._check_login_dialog():
            logger.error("检测到'该账号已登录'对话框！微信账号已被踢下线，停止自动回复！")
            logger.error("请人工登录微信后再重新启动 bot")
            self._running = False
            return

        unread_sessions = self.wechat.get_all_unread_sessions()
        if not unread_sessions:
            return

        # Limit: only count ACTUAL replies against the limit
        # Sessions with no new message don't consume quota
        max_replies_per_cycle = self._max_replies_per_cycle
        replied_count = 0

        for session_name in unread_sessions:
            if replied_count >= max_replies_per_cycle:
                logger.info("已达单次循环上限 {} 个回复，剩余会话将在下次循环处理",
                            max_replies_per_cycle)
                break

            # I2: 多信号会话过滤（白名单 > 黑名单 > skip_patterns > 旧群名启发）
            skip_reason = self._should_skip_session(session_name)
            if skip_reason:
                logger.debug("跳过会话 [{}] 原因: {}", session_name, skip_reason)
                self._total_skipped += 1
                continue

            logger.info("处理未读会话: {}", session_name)
            self._emit_log('info', f"📩 检测到新消息: {session_name}")
            did_reply = self._handle_session(session_name)

            if did_reply:
                replied_count += 1
                # Add random delay after actually replying
                cooldown = random.uniform(0.5, 1)
                logger.info("处理完成，冷却 {}s 后再继续...", int(cooldown))
                self._emit_log('info', f"✅ 处理完成，等待 {int(cooldown)} 秒后继续")
                time.sleep(cooldown)

            # 每处理完一个会话都被动检查安全弹窗（passive，不激活窗口）
            # 原先的 `replied_count < len(unread_sessions)` 永远为真，逻辑无意义
            if self._check_login_dialog():
                logger.error("检测到'该账号已登录'对话框，停止处理并退出任务")
                self._running = False
                return

    def _handle_session(self, session_name: str) -> bool:
        """
        处理单个会话：打开 → 读取消息 → 聚合等待 → AI 回复 → 发送

        Returns:
            True = 实际回复了消息, False = 未回复（无新消息/跳过等）
        """
        logger.info("[{}] 开始处理会话...", session_name)
        self._emit_log('info', f"🔄 开始处理会话: {session_name}")
        
        # 1. 打开会话
        if not self.wechat.open_session(session_name):
            logger.warning("[{}] 打开会话失败", session_name)
            self._emit_log('warning', f"❗ 打开会话失败: {session_name}")
            return False

        # 2. 读取消息列表，判断是否有新消息
        messages = self.wechat.get_latest_messages(count=20)
        logger.info("[{}] 读取到 {} 条消息", session_name, len(messages) if messages else 0)
        if not messages:
            self._emit_log('debug', f"📭 {session_name}: 读取消息为空")
            return False

        # ② 二次群消息检测（通过消息发送者多样性）
        if self._is_group_by_messages(messages):
            logger.info("检测到群聊（多发送者），跳过: {}", session_name)
            self._emit_log('debug', f"👥 检测到群聊，跳过: {session_name}")
            self._total_skipped += 1
            return False

        new_msg = self._get_new_message_from_other(session_name, messages)
        if not new_msg:
            logger.debug("会话 {} 无新消息需要回复", session_name)
            self._emit_log('debug', f"💤 {session_name}: 无新消息需要回复")
            return False

        content = new_msg.get("content", "").strip()
        if not content and new_msg.get("type") != "image":
            self._emit_log('debug', f"💤 {session_name}: 空消息，跳过")
            return False

        # ② 过滤系统消息
        if self._is_system_message(content):
            logger.debug("跳过系统消息: {}", content[:30])
            self._emit_log('debug', f"🔕 跳过系统消息: {content[:30]}")
            self._total_skipped += 1
            return False

        # ③ 消息去重：检查指纹是否已回复过
        fingerprint = self._make_fingerprint(session_name, content)
        if fingerprint == self._replied_fingerprints.get(session_name):
            logger.debug("跳过已回复消息: {} [{}]", session_name, content[:30])
            self._emit_log('debug', f"♻️ 已回复过，跳过: {session_name}")
            self._total_skipped += 1
            return False

        logger.info("新消息 [{}]: {}", session_name, content[:80])
        self._emit_log('info', f"💬 收到消息 [{session_name}]: {content[:50]}")

        # ★ 记录消息到达时间（拟人化延迟从此刻开始计算）
        msg_arrival_time = time.time()

        # ═══════════════════════════════════════════════════════
        # 3. 消息聚合窗口：等待对方发完
        # 如果对方连续发送多条消息/图片，不会每条都回复
        # 而是等“安静期”过了再统一回复
        # ═══════════════════════════════════════════════════════
        all_messages = list(messages)
        last_msg_count = len(messages)

        # I5: quiet_period <= 0 时不进入 burst 等待循环，直接处理（最低延迟模式）
        skip_burst = (self._burst_quiet_period <= 0) or (self._burst_max_wait <= 0)
        if skip_burst:
            logger.debug("[{}] 已禁用消息聚合（quiet_period<=0），直接处理", session_name)
        else:
            logger.info("[{}] 进入消息聚合窗口（安静期{}s，最大等待{}s）",
                        session_name, self._burst_quiet_period, self._burst_max_wait)

        quiet_elapsed = 0.0
        total_elapsed = 0.0

        while not skip_burst and total_elapsed < self._burst_max_wait:
            time.sleep(self._burst_poll_interval)
            total_elapsed += self._burst_poll_interval

            # 重新读取最新消息
            updated_msgs = self.wechat.get_latest_messages(count=20)
            current_count = len(updated_msgs) if updated_msgs else last_msg_count

            if updated_msgs and current_count > last_msg_count:
                # 有新消息到达，重置安静计时器
                all_messages = updated_msgs
                last_msg_count = current_count
                quiet_elapsed = 0.0
                logger.debug("[{}] 检测到新消息（共{}条），重置安静计时",
                             session_name, current_count)
            else:
                # 没有新消息
                quiet_elapsed += self._burst_poll_interval
                if quiet_elapsed >= self._burst_quiet_period:
                    logger.info("[{}] 安静期已达{}s，对方应该发完了", session_name, quiet_elapsed)
                    break
        else:
            # skip_burst=True 时 while 条件从一开始就是 False，else 也会触发，
            # 这种情况下不要打"达到最大等待"误导日志
            if not skip_burst:
                logger.info("[{}] 达到最大等待{}s，开始处理", session_name, self._burst_max_wait)

        # ═══════════════════════════════════════════════════════
        # 4. 汇总所有消息：收集文本 + 图片
        # ═══════════════════════════════════════════════════════
        burst_texts = self._collect_texts(all_messages)
        image_paths = self._collect_images(all_messages)

        # 组合文本内容：如果有文字消息就拼接，否则给 AI 提示
        if burst_texts:
            combined_text = "\n".join(burst_texts)
        elif image_paths:
            combined_text = f"朋友发了{len(image_paths)}张图片给你看"
        else:
            combined_text = content

        logger.info("[{}] 消息汇总：{}条文本，{}张图片",
                    session_name, len(burst_texts), len(image_paths))
        self._emit_log('info', f"📊 消息汇总: {len(burst_texts)}条文本, {len(image_paths)}张图片")

        # 5. 获取历史上下文
        context = self.context.get_context(session_name)

        # 6. 调用 headeep-server 生成回复（区分文本/图片）
        #    注意：用户消息记录推迟到 AI 成功 + 发送成功之后，
        #    避免 AI 失败/发送失败时上下文里残留"用户说了 X 但没回复"的脏数据
        self._emit_log('info', "🤖 AI 生成回复中...")
        if image_paths:
            reply = self.client.chat_with_images(
                message=combined_text,
                image_paths=image_paths,
                context=context,
                system_prompt=self.system_prompt,
            )
            logger.info("图片消息处理: {} 张图片", len(image_paths))
        else:
            reply = self.client.chat(
                message=combined_text,
                context=context,
                system_prompt=self.system_prompt,
            )

        if not reply:
            logger.warning("AI 未生成回复: {}", session_name)
            self._emit_log('warning', f"⚠️ AI 未生成回复: {session_name}")
            # ★ AI失败时也设置冷却，防止无限重试同一会话
            self._replied_msg_count[session_name] = len(all_messages)
            self._reply_timestamps[session_name] = time.time()
            return False

        self._emit_log('success', f"✨ AI 回复: {reply[:60]}")

        # 7. 拟人化等待
        elapsed = time.time() - msg_arrival_time
        wait_time = self.limiter.wait_for_reply(
            message_length=len(combined_text),
            reply_length=len(reply),
            elapsed_since_arrival=elapsed,
        )
        if wait_time and wait_time > 0:
            self._emit_log('info', f"⏳ 拟人化等待 {int(wait_time)} 秒...")

        # 8. 分段发送（段间延迟也是拟人化的）
        success = self.splitter.send_with_typing(reply, self.wechat.send_message)

        if success:
            # 9. 发送成功后才把 user + assistant 都记到上下文（保持时间顺序）
            self.context.add_message(session_name, "user", combined_text)
            self.context.add_message(session_name, "assistant", reply)

            # 10. 记录已回复指纹（防止重复回复）
            self._replied_fingerprints[session_name] = fingerprint

            # I1: 状态落盘，让 bot 重启时不丢去重/冷却状态
            self._save_state()

            # ★ 记录消息数量水印和回复时间戳
            self._replied_msg_count[session_name] = len(all_messages)
            self._reply_timestamps[session_name] = time.time()

            self._total_replied += 1
            logger.info("回复成功 [{}]: {}（累计 {} 条）",
                         session_name, reply[:80], self._total_replied)

            # Fire reply callbacks (for GUI chat log)
            for cb in self._on_reply_callbacks:
                try:
                    cb(session_name, combined_text, reply)
                except Exception:
                    pass
            # 清理临时图片文件
            for img_path in (image_paths or []):
                try:
                    if os.path.exists(img_path):
                        os.remove(img_path)
                except Exception:
                    pass
            return True
        else:
            logger.error("回复发送失败: {}", session_name)
            # 清理临时图片文件
            for img_path in (image_paths or []):
                try:
                    if os.path.exists(img_path):
                        os.remove(img_path)
                except Exception:
                    pass
            return False

    def _get_new_message_from_other(self, session_name: str, messages: list[dict]) -> dict | None:
        """
        从消息列表中判断是否有对方刚发的新消息
        
        防御机制：
        1. 消息数量水印：消息数未增加 = 没有新消息
        2. 回复冷却：回复后 4秒内不处理“新”消息（防止 OCR 伪影）
        3. 指纹去重：已回复过的内容不再重复回复
        
        Returns:
            新消息 dict 或 None
        """
        if not messages:
            return None
        
        # ★ 收集当前所有对方消息内容
        other_contents = []
        last_other_msg = None
        for msg in messages:
            is_self = msg.get("is_self", False)
            if not is_self:
                c = msg.get("content", "").strip()
                if c:
                    other_contents.append(c)
                last_other_msg = msg  # 持续更新，最后就是最新的
        
        if last_other_msg is None or not other_contents:
            return None
                
        content = other_contents[-1]  # 最后一条对方消息
        msg_type = last_other_msg.get("type", "text")
                
        # 图片消息也需要处理（content 可能是"[图片]"）
        if not content and msg_type != "image":
            return None
        
        # ★ 初始化已知集合
        if session_name not in self._known_other_contents:
            self._known_other_contents[session_name] = set()
        
        known = self._known_other_contents[session_name]

        # ★ I1 修复：首次接触 —— 把历史标为已知，但保留最后一条作为新消息处理
        # 旧行为是把全部消息标已知 + return None，意味着 bot 从未交互过的好友的
        # 第一条新消息一定被吞，违反 ≥99% 准确率目标。
        # 现在我们信任：这个 session 出现在 unread_sessions 里就一定有未读消息，
        # 最新一条就是要回复的目标。
        if not known:
            if len(other_contents) > 1:
                known.update(other_contents[:-1])
            logger.info("[{}] 首次接触，已知历史{}条，处理最新消息: {}",
                        session_name, max(0, len(other_contents) - 1),
                        content[:30])
            # 继续下落到下面的指纹/冷却/系统消息检查

        # ★ 防御1：内容集合比对（核心机制）
        # 如果最后对方消息内容在已知集合中，说明不是新消息
        # 即使 OCR 数量波动读到更多旧消息，只要内容见过就不算新
        if content in known:
            logger.debug("[{}] 内容已见过('{}'), 无新消息",
                         session_name, content[:30])
            # 同时更新集合（OCR可能新读到一些旧消息内容）
            known.update(other_contents)
            return None

        # ★ 防御2：回复冷却（4秒内的"新消息"极可能是 OCR 伪影）
        last_reply_time = self._reply_timestamps.get(session_name, 0)
        if last_reply_time > 0 and time.time() - last_reply_time < 4.0:
            logger.debug("[{}] 回复冷却中 ({:.1f}s), 跳过",
                         session_name, time.time() - last_reply_time)
            known.update(other_contents)
            return None

        # ★ 过滤安全弹窗文字（OCR 可能把弹窗当消息）
        if self._is_system_message(content):
            logger.debug("跳过弹窗文字: {}", content[:30])
            known.update(other_contents)  # I11: 与其他 return-None 分支保持一致
            return None

        # 检查是否已回复过（指纹匹配）
        fingerprint = self._make_fingerprint(session_name, content)
        if fingerprint == self._replied_fingerprints.get(session_name):
            known.update(other_contents)
            return None

        # ★ 确认是新消息，更新已知集合
        known.update(other_contents)
        return last_other_msg
    
    def _collect_texts(self, messages: list[dict]) -> list[str]:
        """
        从消息列表中收集对方的文本消息

        规则：
        - 只收集对方发的消息（排除 is_self）
        - 排除图片占位符（[图片]）
        - 排除系统消息
        - 保留有意义的文本内容

        Args:
            messages: 消息列表

        Returns:
            文本消息列表
        """
        texts = []
        for msg in messages:
            if msg.get("is_self", False):
                continue
            if msg.get("type") == "image":
                continue
            content = msg.get("content", "").strip()
            if not content:
                continue
            if self._is_system_message(content):
                continue
            # 排除纯图片占位符
            if content == "[图片]":
                continue
            texts.append(content)

        if texts:
            logger.debug("收集到 {} 条文本消息", len(texts))
        return texts

    def _collect_images(self, messages: list[dict]) -> list[str]:
        """
        从消息列表中收集对方发送的图片，并保存到本地

        规则：
        - 只收集对方发的图片（排除 is_self）
        - 最多收集 max_images 张（默认 5 张）

        Args:
            messages: 消息列表

        Returns:
            图片文件路径列表
        """
        image_paths = []
        for msg in messages:
            if msg.get("is_self", False):
                continue
            if msg.get("type") != "image":
                continue
            if len(image_paths) >= self._burst_max_images:
                break

            raw = msg.get("_raw")
            path = self.wechat.save_image(raw)
            if path:
                image_paths.append(path)

        if image_paths:
            logger.info("收集到 {} 张图片", len(image_paths))

        return image_paths

    @staticmethod
    def _make_fingerprint(session_name: str, content: str) -> str:
        """
        生成消息指纹（用于去重）
        使用 session_name + content 的 MD5，防止不同好友发相同内容被误判

        Args:
            session_name: 会话名称
            content: 消息内容

        Returns:
            指纹字符串
        """
        raw = f"{session_name}:{content}"
        return hashlib.md5(raw.encode("utf-8")).hexdigest()

    def _should_skip_session(self, session_name: str) -> str | None:
        """
        I2: 多信号会话过滤入口。返回非 None 的字符串表示跳过原因。

        优先级：
          1. 白名单非空 → 仅白名单内回复
          2. 黑名单命中 → 跳过
          3. skip_patterns 命中 → 跳过（公众号 / 服务号 / 群通知 等）
        旧实现把 "团队/官方/客服" 也算非好友，会误杀 "团队张三""客服小李" 这类好友。
        新实现移到 config.reply_filter，由用户控制。
        """
        if self._whitelist:
            if session_name not in self._whitelist:
                return "not in whitelist"

        if session_name in self._blacklist:
            return "in blacklist"

        for kw in self._skip_patterns:
            if kw and kw in session_name:
                return f"matched skip pattern: {kw}"

        return None

    # 保留旧 API 名以防其他模块/测试代码引用
    def _is_group_chat(self, session_name: str) -> bool:
        return self._should_skip_session(session_name) is not None

    def _is_group_by_messages(self, messages: list[dict]) -> bool:
        """
        通过消息列表中的发送者多样性判断是否为群聊。
        门槛由 config.reply_filter.group_sender_threshold 控制（默认 2）。
        注意：视觉模式 sender 字段恒为 ""，本规则不生效。
        """
        senders = set()
        for msg in messages:
            if not msg.get("is_self", False):
                sender = msg.get("sender", "")
                if sender:
                    senders.add(sender)
        return len(senders) >= self._group_sender_threshold

    @staticmethod
    def _is_system_message(content: str) -> bool:
        """判断是否为微信系统消息或安全弹窗文字"""
        system_keywords = [
            "对方已通过", "你已添加了", "以下是新消息",
            "该用户不存在", "消息已发出", "被对方撤回",
            "拍了拍", "以下为新消息",
            "邀请你加入了", "已退出群聊",
            "该消息被", "查看更多消息",
            # 安全弹窗关键词（OCR 可能把弹窗文字当成消息）
            "该账号已登录", "账号已登录", "我知道了",
            "重新登录", "在其他设备登录", "你的账号在",
            "确认登录", "退出登录",
        ]
        return any(kw in content for kw in system_keywords)

