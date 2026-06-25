"""
长文本分段发送模块
将 AI 生成的长回复拆分为多段，模拟真人打字习惯
分段间隔基于"打字速度"动态计算，而非固定延迟
"""
import random
import time
from loguru import logger


class TextSplitter:
    """文本分段器（拟人化版）"""

    # 自然分段符号
    SPLIT_CHARS = ["。", "！", "？", "～", "…", ".", "!", "?", "\n"]
    # 每段最大字符数
    MAX_SEGMENT = 80

    def __init__(self, typing_speed_min: float = 2.5, typing_speed_max: float = 4.5):
        """
        Args:
            typing_speed_min: 打字速度下限（字/秒）
            typing_speed_max: 打字速度上限（字/秒）
        """
        self.typing_speed_min = typing_speed_min
        self.typing_speed_max = typing_speed_max

    def split(self, text: str) -> list[str]:
        """
        将长文本按自然断句拆分为多段

        Args:
            text: 原始回复文本

        Returns:
            分段后的文本列表
        """
        text = text.strip()
        if not text:
            return []

        # 短文本直接返回
        if len(text) <= self.MAX_SEGMENT:
            return [text]

        segments = []
        remaining = text

        while remaining:
            if len(remaining) <= self.MAX_SEGMENT:
                segments.append(remaining)
                break

            # 在 MAX_SEGMENT 范围内找最后一个分段符号
            cut_pos = -1
            for char in self.SPLIT_CHARS:
                pos = remaining[:self.MAX_SEGMENT].rfind(char)
                if pos > cut_pos:
                    cut_pos = pos

            if cut_pos > 0:
                # 在分段符号后切断
                segments.append(remaining[:cut_pos + 1])
                remaining = remaining[cut_pos + 1:].lstrip()
            else:
                # 找不到分段符号，硬切
                segments.append(remaining[:self.MAX_SEGMENT])
                remaining = remaining[self.MAX_SEGMENT:]

        # 过滤空段
        segments = [s for s in segments if s.strip()]
        logger.debug("文本分段: {} 字 → {} 段", len(text), len(segments))
        return segments

    def _calc_segment_delay(self, segment_length: int) -> float:
        """
        计算分段间延迟（模拟打完一段后，"打下一段"的打字时间）

        真人打字模式：
        - 打完上一段后，短暂停顿（切换思绪、看屏幕）
        - 然后开始"打"下一段，字数越多耗时越久

        Args:
            segment_length: 下一段的字数

        Returns:
            延迟秒数
        """
        # 短暂停顿（打完一段后喘口气）
        pause = random.uniform(0.5, 1.5)

        # 模拟打字下一段的时间
        typing_speed = random.uniform(self.typing_speed_min, self.typing_speed_max)
        typing_time = segment_length / typing_speed

        # 偶尔额外犹豫（10% 概率）
        extra = 0.0
        if random.random() < 0.1:
            extra = random.uniform(1.0, 3.0)

        return pause + typing_time + extra

    def send_with_typing(self, text: str, send_func) -> bool:
        """
        分段发送文本，每段之间根据字数动态延迟，模拟真人打字

        延迟模型：
        - 第一段：立即发送（已经"想好"了开头）
        - 后续段：停顿 + 打字时间 + 偶尔犹豫

        Args:
            text: 待发送文本
            send_func: 发送函数，接受一个字符串参数

        Returns:
            是否全部发送成功
        """
        segments = self.split(text)
        success = True

        for i, segment in enumerate(segments):
            try:
                # 非第一段：模拟"打下一段"的时间
                if i > 0:
                    delay = self._calc_segment_delay(len(segment))
                    logger.debug("分段间隔: {:.1f}s（下一段 {} 字）", delay, len(segment))
                    time.sleep(delay)

                send_func(segment)
                logger.info("发送分段 [{}/{}]: {}", i + 1, len(segments), segment[:30])

            except Exception as e:
                logger.error("发送分段失败 [{}/{}]: {}", i + 1, len(segments), e)
                success = False
                break

        return success
