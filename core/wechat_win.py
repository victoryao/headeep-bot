"""
Windows 微信自动化模块
基于 wxauto 实现微信窗口定位、消息读取、消息发送
支持多开微信实例（通过窗口句柄区分）
支持图片消息检测与保存
支持硬件键鼠盒子（HID）即插即用，自动降级到 wxauto
"""
from __future__ import annotations

import os
import time
import uuid
from typing import Optional
from loguru import logger

try:
    from wxautox4 import WeChat
    WX_BACKEND = 'wxautox4'
except ImportError:
    WeChat = None
    try:
        from wxauto import WeChat
        WX_BACKEND = 'wxauto'
    except ImportError:
        WX_BACKEND = None
        logger.warning("wxauto/wxautox4 未安装，将使用视觉自动化模式")

# Vision-based fallback (WeChat 4.0+ compatible)
try:
    from core.wechat_vision import WeChatVision
    HAS_VISION = True
except ImportError:
    WeChatVision = None
    HAS_VISION = False

# HID 硬件键鼠（可选依赖）
try:
    from core.hid_input import WuyaHidDevice, get_hid_device
except ImportError:
    WuyaHidDevice = None
    get_hid_device = None


class WeChatWin:
    """Windows 微信自动化控制器（支持多实例）"""

    def __init__(self, hwnd: int = 0, label: str = "", hid_config: dict = None):
        """
        Args:
            hwnd: 微信窗口句柄（0=自动查找第一个）
            label: 实例标签（用于日志区分，如"微信A"、"微信B"）
            hid_config: HID 硬件键鼠配置（来自 settings.yaml 的 hid_input 段）
                        None 表示不启用 HID 检测
        """
        if WeChat is None and not HAS_VISION:
            raise RuntimeError("wxauto/wxautox4 未安装，且视觉自动化也不可用")
        self.wx: Optional[WeChat] = None
        self._vision: Optional[WeChatVision] = None
        self._use_vision = False  # Whether using vision backend
        self.hwnd = hwnd
        # 注意：if-else 优先级低于 or，必须加括号，否则 hwnd=0 时 label 会被丢弃
        self.label = label or (f"WX-{hwnd}" if hwnd else "WX-default")

        # HID 硬件键鼠（即插即用）
        self._hid: Optional[WuyaHidDevice] = None
        self._hid_config = hid_config or {}
        if get_hid_device and hid_config is not None:
            self._hid = get_hid_device(hid_config)
            if self._hid:
                logger.info("[{}] HID 硬件键鼠已启用: {}", self.label, self._hid.device_info)
            else:
                logger.info("[{}] HID 未检测到，使用 wxauto 软件操作", self.label)

        # I9: HID+wxauto 模式下用懒加载 OCR 动态定位输入框，
        # 失败/未装 RapidOCR 时回退到固定百分比
        self._ocr_engine = None
        self._ocr_tried = False

    def connect(self) -> bool:
        """
        连接微信客户端
        优先使用 wxauto/wxautox4，失败则降级到视觉自动化

        Returns:
            是否连接成功
        """
        # 1. Try wxauto/wxautox4 first
        if WeChat is not None:
            try:
                if self.hwnd:
                    self.wx = WeChat(self.hwnd)
                    logger.info("[{}] 微信客户端连接成功 (hwnd={}, backend={})", self.label, self.hwnd, WX_BACKEND)
                else:
                    self.wx = WeChat()
                    logger.info("[{}] 微信客户端连接成功（自动查找, backend={}）", self.label, WX_BACKEND)
                return True
            except Exception as e:
                logger.warning("[{}] wxauto 连接失败: {}，尝试视觉模式", self.label, e)
                self.wx = None
        
        # 2. Fallback to vision-based automation
        if HAS_VISION:
            try:
                self._vision = WeChatVision(hwnd=self.hwnd, label=self.label, hid_device=self._hid)
                if self._vision.connect():
                    self._use_vision = True
                    logger.info("[{}] 使用视觉自动化模式连接成功 (WeChat 4.0+ 兼容)", self.label)
                    return True
            except Exception as e:
                logger.error("[{}] 视觉自动化连接也失败: {}", self.label, e)
        
        logger.error("[{}] 所有连接方式均失败", self.label)
        return False

    def is_connected(self) -> bool:
        """检查微信是否已连接"""
        if self._use_vision and self._vision:
            return self._vision.is_connected()
        return self.wx is not None

    def dismiss_login_dialog(self):
        """检测并关闭'该账号已登录'对话框"""
        if self._use_vision and self._vision:
            self._vision._dismiss_login_dialog()

    def hid_active(self) -> bool:
        """HID 硬件键鼠是否可用"""
        return self._hid is not None and self._hid.available

    def _get_window_rect(self) -> tuple[int, int, int, int]:
        """
        获取微信窗口位置和尺寸

        Returns:
            (left, top, width, height)
        """
        # 视觉后端激活时优先用其窗口坐标（pygetwindow，已经动态查询）
        if self._use_vision and self._vision:
            try:
                return self._vision._get_window_rect()
            except Exception:
                pass
        try:
            import ctypes
            from ctypes import wintypes  # ★ 子模块需显式导入，否则 ctypes.wintypes 触发 AttributeError
            rect = wintypes.RECT()
            hwnd = self.wx.hwnd if hasattr(self.wx, 'hwnd') else 0
            if hwnd:
                ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
                return (rect.left, rect.top,
                        rect.right - rect.left, rect.bottom - rect.top)
        except Exception as e:
            logger.debug("[{}] 获取窗口矩形失败: {}", self.label, e)
        # 兜底：假设常见分辨率
        return (0, 0, 1000, 750)

    def _chat_input_pos(self) -> tuple[int, int]:
        """
        聊天输入框中心坐标（基于窗口位置）

        I9: HID+wxauto 模式下也优先用 OCR 找"发送"按钮做动态定位，
        OCR 不可用/没装 RapidOCR 时回退到固定百分比。视觉模式下走 self._vision。
        """
        left, top, w, h = self._get_window_rect()

        if self._use_vision and self._vision:
            try:
                return self._vision._chat_input_pos()
            except Exception:
                pass

        # 懒加载 OCR
        ocr_pos = self._ocr_input_pos_via_send_button(left, top, w, h)
        if ocr_pos:
            return ocr_pos

        # 兜底固定百分比
        x = left + int(w * 0.65)
        y = top + int(h * 0.85)
        return x, y

    def _ocr_input_pos_via_send_button(self, left, top, w, h):
        """用 RapidOCR 找窗口底部的"发送"按钮，按比例推算输入框坐标。
        失败返回 None。仅在 HID 启用时尝试，避免无谓 OCR 开销。"""
        if not self.hid_active():
            return None
        if self._ocr_engine is None and not self._ocr_tried:
            self._ocr_tried = True
            try:
                from rapidocr_onnxruntime import RapidOCR
                import pyautogui  # noqa: F401
                self._ocr_engine = RapidOCR()
                logger.debug("[{}] OCR 引擎已为 HID 模式懒加载", self.label)
            except Exception as e:
                logger.debug("[{}] OCR 引擎懒加载失败: {}", self.label, e)
                self._ocr_engine = None
        if self._ocr_engine is None:
            return None
        try:
            import pyautogui
            img = pyautogui.screenshot(region=(left, top, w, h))
            result, _ = self._ocr_engine(img)
            if not result:
                return None
            for r in result:
                text = r[1].strip() if len(r) > 1 else ''
                box = r[0]
                ys = [p[1] for p in box]
                avg_y = sum(ys) / len(ys)
                if avg_y < h * 0.8:  # 只看底部 20% 区域
                    continue
                if '发送' in text:
                    xs = [p[0] for p in box]
                    btn_left = min(xs)
                    btn_right = max(xs)
                    btn_top = min(ys)
                    btn_bottom = max(ys)
                    btn_h = btn_bottom - btn_top
                    btn_center_y = (btn_top + btn_bottom) / 2
                    inp_y = top + int(btn_center_y - btn_h * 1.5)
                    sidebar_right = btn_left * 0.38
                    inp_x = left + int((sidebar_right + btn_left) / 2)
                    return (inp_x, inp_y)
        except Exception as e:
            logger.debug("[{}] OCR 动态定位输入框失败: {}", self.label, e)
        return None

    def _search_box_pos(self) -> tuple[int, int]:
        """搜索框中心坐标"""
        left, top, w, h = self._get_window_rect()
        # 搜索框在窗口左上方，约 15% 宽度位置、8% 高度位置
        x = left + int(w * 0.15)
        y = top + int(h * 0.08)
        return x, y

    def _search_result_pos(self) -> tuple[int, int]:
        """搜索结果第一项中心坐标"""
        left, top, w, h = self._get_window_rect()
        # 搜索结果在搜索框下方，约 15% 宽度、18% 高度
        x = left + int(w * 0.15)
        y = top + int(h * 0.18)
        return x, y

    def get_session_list(self) -> list[str]:
        """
        获取当前会话列表（左侧聊天列表）

        Returns:
            会话名称列表
        """
        if not self.is_connected():
            return []
        try:
            if self._use_vision:
                return self._vision.get_session_list()
            sessions = self.wx.GetSessionList()
            logger.info("[{}] 获取会话列表: {} 个", self.label, len(sessions))
            return sessions
        except Exception as e:
            logger.error("[{}] 获取会话列表失败: {}", self.label, e)
            return []

    def open_session(self, name: str) -> bool:
        """
        打开指定会话（点击左侧列表中的联系人）

        Args:
            name: 联系人昵称或备注名

        Returns:
            是否成功打开
        """
        if not self.is_connected():
            return False
        try:
            if self._use_vision:
                return self._vision.open_session(name)
            if self.hid_active():
                # HID 模式：搜索 → 点击搜索结果
                logger.info("[{}] [HID] 打开会话: {}", self.label, name)
                sx, sy = self._search_box_pos()
                self._hid.click(sx, sy)
                time.sleep(0.3)
                self._hid.type_text(name)
                time.sleep(1.2)
                rx, ry = self._search_result_pos()
                self._hid.click(rx, ry)
                time.sleep(0.5)
                self._hid.press_escape()  # 关闭搜索面板
            else:
                self.wx.ChatWith(name)
                logger.info("[{}] 打开会话: {}", self.label, name)
                time.sleep(0.5)
            return True
        except Exception as e:
            logger.error("[{}] 打开会话失败 [{}]: {}", self.label, name, e)
            return False

    def get_latest_messages(self, count: int = 5) -> list[dict]:
        """
        获取当前会话的最新消息
        支持新版 wxauto（对象格式）和旧版（元组格式）

        Args:
            count: 获取消息条数

        Returns:
            [{"sender": "...", "content": "...", "is_self": False, "type": "text|image", "_raw": msg_obj}]
        """
        if not self.is_connected():
            return []
        try:
            if self._use_vision:
                return self._vision.get_latest_messages(count)
            msgs = self.wx.GetAllMessage()
            result = []
            for msg in msgs[-count:]:
                parsed = self._parse_message(msg)
                if parsed:
                    result.append(parsed)
            logger.debug("[{}] 获取最新消息: {} 条", self.label, len(result))
            return result
        except Exception as e:
            logger.error("[{}] 获取消息失败: {}", self.label, e)
            return []

    def _parse_message(self, msg) -> dict | None:
        """
        解析单条消息，兼容新版 wxauto 对象格式和旧版元组格式

        新版: msg.content, msg.type, msg.sender  (对象属性)
        旧版: (sender, content, is_self) 或 (content, is_self)  (元组)
        """
        try:
            # 新版 wxauto: 对象格式
            if hasattr(msg, 'content') and hasattr(msg, 'type'):
                msg_type = getattr(msg, 'type', 'text')
                content = getattr(msg, 'content', '')
                sender = getattr(msg, 'sender', '')
                is_self = msg_type == 'self'

                # 图片消息检测
                is_image = (msg_type == 'image' or
                            content == '[图片]' or
                            content.startswith('[图片]'))

                return {
                    "sender": sender,
                    "content": content,
                    "is_self": is_self,
                    "type": "image" if is_image else msg_type,
                    "_raw": msg,
                }

            # 旧版 wxauto: 元组格式
            if isinstance(msg, (list, tuple)):
                if len(msg) >= 3:
                    return {
                        "sender": msg[0],
                        "content": msg[1],
                        "is_self": msg[2],
                        "type": "image" if str(msg[1]) == '[图片]' else "text",
                        "_raw": None,
                    }
                elif len(msg) == 2:
                    return {
                        "sender": "",
                        "content": msg[0],
                        "is_self": msg[1],
                        "type": "image" if str(msg[0]) == '[图片]' else "text",
                        "_raw": None,
                    }

            return None
        except Exception as e:
            logger.warning("[{}] 解析消息失败: {}", self.label, e)
            return None

    def save_image(self, msg_raw) -> str | None:
        """
        保存图片消息到本地临时目录

        支持新版 wxauto 的 msg.download() 方法，
        也支持手动从微信缓存目录复制。

        Args:
            msg_raw: wxauto 原始消息对象

        Returns:
            保存后的文件路径，失败返回 None
        """
        if msg_raw is None:
            return None

        # 优先使用 wxauto 的 download() 方法
        if hasattr(msg_raw, 'download'):
            try:
                save_dir = os.path.join("data", "images")
                os.makedirs(save_dir, exist_ok=True)
                saved_path = msg_raw.download(save_dir)
                if saved_path and os.path.exists(saved_path):
                    logger.info("[{}] 图片已保存: {}", self.label, saved_path)
                    return saved_path
                else:
                    logger.warning("[{}] download() 返回无效路径", self.label)
            except Exception as e:
                logger.warning("[{}] download() 失败: {}", self.label, e)

        # 兜底：尝试从 msg.content 获取图片路径（某些版本 content 是路径）
        if hasattr(msg_raw, 'content'):
            content = msg_raw.content
            if content and os.path.isfile(content):
                return content

        logger.warning("[{}] 无法保存图片", self.label)
        return None

    def save_recent_images(self, count: int = 10) -> list[str]:
        """
        保存当前会话中最近的图片消息

        Args:
            count: 检查最近多少条消息

        Returns:
            保存的图片文件路径列表
        """
        if not self.is_connected():
            return []

        # 视觉后端拿不到 wxauto 的原始 message 对象，无法保存图片
        if self._use_vision:
            logger.debug("[{}] 视觉模式暂不支持批量保存图片", self.label)
            return []

        try:
            msgs = self.wx.GetAllMessage()
            saved_paths = []
            for msg in msgs[-count:]:
                parsed = self._parse_message(msg)
                if parsed and parsed.get("type") == "image" and not parsed.get("is_self"):
                    path = self.save_image(parsed.get("_raw"))
                    if path:
                        saved_paths.append(path)
            if saved_paths:
                logger.info("[{}] 保存了 {} 张图片", self.label, len(saved_paths))
            return saved_paths
        except Exception as e:
            logger.error("[{}] 保存图片失败: {}", self.label, e)
            return []

    def get_last_message_from_other(self) -> Optional[dict]:
        """
        获取对方发来的最后一条消息

        Returns:
            {"sender": "...", "content": "..."} 或 None
        """
        messages = self.get_latest_messages(count=10)
        # 从后往前找第一条非自己发的消息
        for msg in reversed(messages):
            if not msg.get("is_self", False):
                return msg
        return None

    def send_message(self, text: str) -> bool:
        """
        在当前会话发送消息

        HID 模式：点击输入框 → 剪贴板粘贴 → 回车发送
        软件模式：使用 wxauto SendMsg
        视觉模式：使用 pyautogui 模拟操作

        Args:
            text: 消息文本

        Returns:
            是否发送成功
        """
        if not self.is_connected():
            return False
        try:
            if self._use_vision:
                return self._vision.send_message(text)
            if self.hid_active():
                # HID 硬件发送：点击输入框 → 粘贴文本 → 回车
                ix, iy = self._chat_input_pos()
                self._hid.click(ix, iy)
                time.sleep(0.15)
                self._hid.type_text(text)
                time.sleep(0.1)
                self._hid.press_enter()
                logger.info("[{}] [HID] 发送消息: {}", self.label, text[:50])
            else:
                self.wx.SendMsg(text)
                logger.info("[{}] 发送消息: {}", self.label, text[:50])
            return True
        except Exception as e:
            logger.error("[{}] 发送消息失败: {}", self.label, e)
            return False

    def send_file(self, file_path: str) -> bool:
        """
        发送文件

        Args:
            file_path: 文件路径

        Returns:
            是否发送成功
        """
        if not self.is_connected():
            return False
        if self._use_vision:
            logger.warning("[{}] 视觉模式暂不支持发送文件", self.label)
            return False
        try:
            self.wx.SendFiles(file_path)
            logger.info("[{}] 发送文件: {}", self.label, file_path)
            return True
        except Exception as e:
            logger.error("[{}] 发送文件失败: {}", self.label, e)
            return False

    def get_friend_list(self) -> list[str]:
        """
        获取通讯录好友列表

        Returns:
            好友昵称列表
        """
        if not self.is_connected():
            return []
        try:
            if self._use_vision:
                return self._vision.get_friend_list()
            # wxauto 获取好友列表
            friends = self.wx.GetFriendList()
            logger.info("[{}] 获取好友列表: {} 人", self.label, len(friends))
            return friends
        except Exception as e:
            logger.error("[{}] 获取好友列表失败: {}", self.label, e)
            return []

    def has_unread(self, session_name: str) -> bool:
        """
        检查指定会话是否有未读消息

        Args:
            session_name: 会话名称

        Returns:
            是否有未读
        """
        if not self.is_connected():
            return False
        if self._use_vision:
            try:
                return self._vision.has_unread(session_name)
            except Exception as e:
                logger.debug("[{}] 视觉模式检查未读失败 [{}]: {}",
                             self.label, session_name, e)
                return False
        try:
            unread = self.wx.GetUnreadSession()
            return session_name in (unread or [])
        except Exception as e:
            logger.debug("[{}] 检查未读失败 [{}]: {}", self.label, session_name, e)
            return False

    def get_all_unread_sessions(self) -> list[str]:
        """
        获取所有有未读消息的会话

        Returns:
            未读会话名称列表
        """
        if not self.is_connected():
            return []
        try:
            if self._use_vision:
                return self._vision.get_all_unread_sessions()
            unread = self.wx.GetUnreadSession()
            result = unread or []
            if result:
                logger.info("[{}] 未读会话: {} 个", self.label, len(result))
            return result
        except Exception as e:
            logger.error("[{}] 获取未读会话失败: {}", self.label, e)
            return []

    def search_and_send_message(self, contact_name: str, message: str) -> bool:
        """
        精确找到某个联系人并发送消息

        通过微信搜索框查找联系人，打开会话窗口后发送消息。
        适用于不在近期会话列表中的联系人。

        HID 模式：全程硬件模拟（搜索 → 点击 → 粘贴 → 回车）
        软件模式：使用 wxauto Search + ChatWith + SendMsg

        Args:
            contact_name: 联系人名称（昵称、备注名、或微信号）
            message: 要发送的消息文本

        Returns:
            是否发送成功
        """
        if not self.is_connected():
            return False

        try:
            if self._use_vision:
                return self._vision.search_and_send_message(contact_name, message)
            if self.hid_active():
                # ── HID 硬件模式 ──
                logger.info("[{}] [HID] 搜索联系人: {}", self.label, contact_name)

                # 1. 点击搜索框
                sx, sy = self._search_box_pos()
                self._hid.click(sx, sy)
                time.sleep(0.4)

                # 2. 输入联系人名
                self._hid.type_text(contact_name)
                time.sleep(1.5)

                # 3. 点击搜索结果第一项
                rx, ry = self._search_result_pos()
                self._hid.click(rx, ry)
                time.sleep(1.0)

                # 4. 点击输入框
                ix, iy = self._chat_input_pos()
                self._hid.click(ix, iy)
                time.sleep(0.2)

                # 5. 输入消息并发送
                self._hid.type_text(message)
                time.sleep(0.1)
                self._hid.press_enter()

                logger.info("[{}] [HID] 成功发送消息给 {}: {}",
                            self.label, contact_name, message[:50])
            else:
                # ── wxauto 软件模式 ──
                logger.info("[{}] 搜索联系人: {}", self.label, contact_name)
                self.wx.Search(contact_name)
                time.sleep(1.5)
                self.wx.ChatWith(contact_name)
                time.sleep(1.0)
                self.wx.SendMsg(message)
                logger.info("[{}] 成功发送消息给 {}: {}",
                            self.label, contact_name, message[:50])
            return True

        except Exception as e:
            logger.error("[{}] 搜索发送消息失败 [{}]: {}", self.label, contact_name, e)
            return False

    def search_and_send_file(self, contact_name: str, file_path: str) -> bool:
        """
        精确找到某个联系人并发送文件

        Args:
            contact_name: 联系人名称
            file_path: 文件路径

        Returns:
            是否发送成功
        """
        if not self.is_connected():
            return False
        if self._use_vision:
            logger.warning("[{}] 视觉模式暂不支持发送文件", self.label)
            return False

        try:
            logger.info("[{}] 搜索联系人并发送文件: {} -> {}", self.label, contact_name, file_path)
            self.wx.Search(contact_name)
            time.sleep(1.5)
            self.wx.ChatWith(contact_name)
            time.sleep(1.0)
            self.wx.SendFiles(file_path)
            logger.info("[{}] 成功发送文件给 {}", self.label, contact_name)
            return True
        except Exception as e:
            logger.error("[{}] 搜索发送文件失败 [{}]: {}", self.label, contact_name, e)
            return False

    def send_to_contacts(self, contacts: list[str], message: str, interval: float = 3.0,
                         rate_limiter=None) -> dict:
        """
        向多个指定联系人发送消息

        Args:
            contacts: 联系人名称列表
            message: 消息文本
            interval: 发送间隔（秒），避免频率过高
            rate_limiter: 可选 RateLimiter。传入时会做 quiet_hours / daily_limit 检查
                          + 自动 record_push() 计数，避免直接调用此方法绕过风控

        Returns:
            {"success": [...], "failed": [...], "skipped": [...]}
        """
        result = {"success": [], "failed": [], "skipped": []}

        for i, contact in enumerate(contacts):
            logger.info("[{}] 批量发送 [{}/{}]: {}", self.label, i + 1, len(contacts), contact)

            # I15: 风控前置 —— 静默时段 / 日限额触发立即中止剩余发送
            if rate_limiter is not None:
                can_push, reason = rate_limiter.check_can_push()
                if not can_push:
                    logger.warning("[{}] 批量发送中止 [{}]: {}", self.label, contact, reason)
                    result["skipped"].extend(contacts[i:])
                    break

            if self.search_and_send_message(contact, message):
                result["success"].append(contact)
                if rate_limiter is not None:
                    try:
                        rate_limiter.record_push()
                    except Exception:
                        pass
            else:
                result["failed"].append(contact)

            # 发送间隔
            if i < len(contacts) - 1:
                time.sleep(interval)

        logger.info("[{}] 批量发送完成: 成功{}人, 失败{}人, 跳过{}人",
                    self.label, len(result["success"]),
                    len(result["failed"]), len(result["skipped"]))
        return result
