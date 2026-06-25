"""
风控限流器
控制消息发送频率、批量推送间隔、夜间禁发等安全策略
支持拟人化延迟模型：阅读时间 + 思考时间 + 打字时间
"""
import random
import time
from datetime import datetime
from loguru import logger


class RateLimiter:
    """风控限流器（拟人化延迟版）"""

    def __init__(self, config: dict):
        """
        Args:
            config: safety 配置段
        """
        # 基础延迟（最低等待时间）
        self.reply_delay_min = config.get("reply_delay_min", 5)
        self.reply_delay_max = config.get("reply_delay_max", 20)

        # 拟人化参数
        self.human_like = config.get("human_like", True)
        self.reading_speed = config.get("reading_speed", 5.0)     # 阅读速度（字/秒）
        self.typing_speed_min = config.get("typing_speed_min", 2.5)  # 打字速度（字/秒）
        self.typing_speed_max = config.get("typing_speed_max", 4.5)
        self.think_time_min = config.get("think_time_min", 2.0)     # 思考时间（秒）
        self.think_time_max = config.get("think_time_max", 5.0)
        self.jitter_chance = config.get("jitter_chance", 0.15)      # 走神概率
        self.jitter_extra_min = config.get("jitter_extra_min", 5.0) # 走神额外等待
        self.jitter_extra_max = config.get("jitter_extra_max", 15.0)
        # 拟人化模式下的绝对硬上限（秒）。reply_delay_max 主要服务于非拟人模式，
        # 拟人计算结果常常远超此值，单独引入硬上限避免被钳到不合理的小数值。
        self.humanlike_max_seconds = config.get("humanlike_max_seconds", 60.0)

        # 批量推送间隔
        self.push_interval_min = config.get("push_interval_min", 15)
        self.push_interval_max = config.get("push_interval_max", 45)

        # 批量休眠
        self.push_batch_size = config.get("push_batch_size", 5)
        self.push_batch_rest_min = config.get("push_batch_rest_min", 300)
        self.push_batch_rest_max = config.get("push_batch_rest_max", 480)

        # 每日上限
        self.daily_push_limit = config.get("daily_push_limit", 80)

        # 禁发时段
        self.quiet_hours_start = config.get("quiet_hours_start", 22)
        self.quiet_hours_end = config.get("quiet_hours_end", 8)

        # 计数器
        self._push_count_today = 0
        self._push_count_batch = 0
        self._last_date = datetime.now().date()

    def is_quiet_hours(self) -> bool:
        """检查当前是否在静默时段"""
        hour = datetime.now().hour
        if self.quiet_hours_start > self.quiet_hours_end:
            return hour >= self.quiet_hours_start or hour < self.quiet_hours_end
        else:
            return self.quiet_hours_start <= hour < self.quiet_hours_end

    def can_push_today(self) -> bool:
        """检查今日推送配额"""
        today = datetime.now().date()
        if today != self._last_date:
            self._push_count_today = 0
            self._last_date = today
            logger.info("新的一天，推送计数重置")

        return self._push_count_today < self.daily_push_limit

    # ==================== 拟人化延迟 ====================

    def calc_human_delay(self, message_length: int, reply_length: int) -> float:
        """
        计算拟人化回复延迟

        模拟真人流程：收到消息 → 阅读 → 思考 → 打字 → 发送
        延迟 = 阅读时间 + 思考时间 + 打字时间 + 随机抖动

        Args:
            message_length: 对方消息字数
            reply_length: AI 回复字数

        Returns:
            建议等待秒数
        """
        if not self.human_like:
            # 非拟人模式：简单随机
            return random.uniform(self.reply_delay_min, self.reply_delay_max)

        # 1. 阅读时间：对方消息越长，阅读越久
        reading_time = max(1.0, message_length / self.reading_speed)

        # 2. 思考时间：短回复想得快，长回复想得久
        if reply_length <= 20:
            think_time = random.uniform(self.think_time_min, self.think_time_max)
        elif reply_length <= 60:
            think_time = random.uniform(self.think_time_min + 1, self.think_time_max + 2)
        else:
            think_time = random.uniform(self.think_time_min + 2, self.think_time_max + 4)

        # 3. 打字时间：按字数计算（真人打字速度有波动）
        typing_speed = random.uniform(self.typing_speed_min, self.typing_speed_max)
        typing_time = reply_length / typing_speed

        # 4. 随机抖动（偶尔走神、做别的事）
        jitter = 0.0
        if random.random() < self.jitter_chance:
            jitter = random.uniform(self.jitter_extra_min, self.jitter_extra_max)

        # 总延迟
        total = reading_time + think_time + typing_time + jitter

        # 拟人化模式下：只保证下限和绝对硬上限，不被 reply_delay_max 钳到非拟人的快回复区间
        total = max(self.reply_delay_min, min(total, self.humanlike_max_seconds))

        # 加一点随机噪声（±10%）
        noise = total * random.uniform(-0.1, 0.1)
        total = max(self.reply_delay_min, total + noise)

        return round(total, 1)

    def wait_for_reply(self, message_length: int = 0, reply_length: int = 0,
                       elapsed_since_arrival: float = 0.0) -> float:
        """
        自动回复前等待（拟人化）

        从消息到达开始计时，AI 调用时间也算在内。
        如果 AI 调用花了 10 秒，实际等待会更短。

        Args:
            message_length: 对方消息字数
            reply_length: AI 回复字数（0 表示还不知道）
            elapsed_since_arrival: 消息到达后已经过去的秒数

        Returns:
            float: 实际等待的秒数
        """
        if reply_length > 0:
            total_delay = self.calc_human_delay(message_length, reply_length)
        else:
            # 还不知道回复多长（还没调 AI），先按基础延迟等
            total_delay = random.uniform(self.reply_delay_min, self.reply_delay_max)

        remaining = max(0.0, total_delay - elapsed_since_arrival)

        if remaining > 0:
            logger.info(
                "拟人延迟: 总 {:.1f}s, 已过 {:.1f}s（AI 调用）, 再等 {:.1f}s",
                total_delay, elapsed_since_arrival, remaining
            )
            time.sleep(remaining)
        else:
            logger.info(
                "拟人延迟: 总 {:.1f}s, AI 调用已耗时 {:.1f}s, 无需额外等待",
                total_delay, elapsed_since_arrival
            )
        
        return remaining

    def wait_for_push(self):
        """批量推送间隔等待"""
        delay = random.uniform(self.push_interval_min, self.push_interval_max)
        logger.info("批量推送等待 {:.1f}s", delay)
        time.sleep(delay)

    def check_batch_rest(self) -> bool:
        """
        检查是否需要批量休眠

        Returns:
            True 表示需要休眠
        """
        self._push_count_batch += 1
        if self._push_count_batch >= self.push_batch_size:
            self._push_count_batch = 0
            rest_time = random.uniform(self.push_batch_rest_min, self.push_batch_rest_max)
            logger.info("批量休眠 {} 分钟", round(rest_time / 60, 1))
            time.sleep(rest_time)
            return True
        return False

    def record_push(self):
        """记录一次推送"""
        self._push_count_today += 1
        logger.debug("今日已推送: {}/{}", self._push_count_today, self.daily_push_limit)

    def check_can_push(self) -> tuple[bool, str]:
        """
        综合检查是否允许推送

        Returns:
            (allowed, reason) - 是否允许 + 原因说明
        """
        if self.is_quiet_hours():
            return False, "当前为静默时段 ({}:00-{}:00)".format(self.quiet_hours_start, self.quiet_hours_end)

        if not self.can_push_today():
            return False, "今日推送已达上限 ({}/{})".format(self._push_count_today, self.daily_push_limit)

        return True, "OK"
