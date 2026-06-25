"""
微信窗口发现模块
自动枚举所有已打开的微信主窗口，返回窗口句柄列表
支持 Windows 多开微信场景
"""
from __future__ import annotations

import sys
from loguru import logger

# 仅在 Windows 上可用
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    # Windows API
    user32 = ctypes.windll.user32
    EnumWindows = user32.EnumWindows
    GetWindowTextW = user32.GetWindowTextW
    GetWindowTextLengthW = user32.GetWindowTextLengthW
    IsWindowVisible = user32.IsWindowVisible
    GetClassNameW = user32.GetClassNameW

    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
else:
    EnumWindows = None


# 微信主窗口类名（固定值，所有版本通用）
WECHAT_CLASS_NAME = "WeChatMainWndForPC"


def find_wechat_windows() -> list[int]:
    """
    枚举所有已打开的微信主窗口

    Returns:
        窗口句柄列表 [hwnd1, hwnd2, ...]
    """
    if sys.platform != "win32":
        logger.warning("当前系统非 Windows，无法枚举微信窗口")
        return []

    hwnds: list[int] = []

    def enum_callback(hwnd: int, _lparam: int) -> bool:
        try:
            # 获取窗口类名
            class_name_buf = ctypes.create_unicode_buffer(256)
            GetClassNameW(hwnd, class_name_buf, 256)
            class_name = class_name_buf.value

            if class_name == WECHAT_CLASS_NAME and IsWindowVisible(hwnd):
                # 获取窗口标题（微信号/昵称）
                title_len = GetWindowTextLengthW(hwnd)
                if title_len > 0:
                    title_buf = ctypes.create_unicode_buffer(title_len + 1)
                    GetWindowTextW(hwnd, title_buf, title_len + 1)
                    title = title_buf.value
                else:
                    title = ""

                hwnds.append(hwnd)
                logger.info("发现微信窗口: hwnd={}, title='{}'", hwnd, title)

        except Exception as e:
            logger.debug("枚举窗口异常: {}", e)

        return True  # 继续枚举

    try:
        EnumWindows(WNDENUMPROC(enum_callback), 0)
    except Exception as e:
        logger.error("枚举微信窗口失败: {}", e)

    logger.info("共发现 {} 个微信窗口", len(hwnds))
    return hwnds


def find_wechat_windows_simple() -> list[dict]:
    """
    枚举微信窗口并返回详细信息

    Returns:
        [{"hwnd": 12345, "title": "微信", "label": "WX-1"}, ...]
    """
    if sys.platform != "win32":
        return []

    results: list[dict] = []

    def enum_callback(hwnd: int, _lparam: int) -> bool:
        try:
            class_name_buf = ctypes.create_unicode_buffer(256)
            GetClassNameW(hwnd, class_name_buf, 256)
            class_name = class_name_buf.value

            if class_name == WECHAT_CLASS_NAME and IsWindowVisible(hwnd):
                title_len = GetWindowTextLengthW(hwnd)
                if title_len > 0:
                    title_buf = ctypes.create_unicode_buffer(title_len + 1)
                    GetWindowTextW(hwnd, title_buf, title_len + 1)
                    title = title_buf.value
                else:
                    title = "微信"

                idx = len(results) + 1
                results.append({
                    "hwnd": hwnd,
                    "title": title,
                    "label": f"微信{idx}",
                })
        except Exception:
            pass
        return True

    try:
        EnumWindows(WNDENUMPROC(enum_callback), 0)
    except Exception as e:
        logger.error("枚举微信窗口失败: {}", e)

    return results
