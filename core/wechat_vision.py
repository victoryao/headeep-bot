"""
Vision-based WeChat automation for WeChat 4.0+
Uses pyautogui + pygetwindow for window interaction
Uses RapidOCR (onnxruntime) for reading messages from screen
Works with any WeChat version without requiring wxauto license
"""
from __future__ import annotations

import os
import time
import random
import hashlib
from typing import Optional
from loguru import logger

try:
    import pyautogui
    import pygetwindow as gw
    HAS_PYAUTOGUI = True
except Exception as e:
    HAS_PYAUTOGUI = False
    # 早期导入时日志文件未配置，直接写文件记录
    try:
        import os, sys
        _log_path = os.path.join(
            os.path.dirname(sys.executable if getattr(sys, 'frozen', False) else os.path.abspath(__file__)),
            'logs', 'import_debug.log'
        )
        os.makedirs(os.path.dirname(_log_path), exist_ok=True)
        with open(_log_path, 'a', encoding='utf-8') as f:
            f.write(f"pyautogui import failed: {type(e).__name__}: {e}\n")
            import traceback
            traceback.print_exc(file=f)
    except Exception:
        pass

try:
    from rapidocr_onnxruntime import RapidOCR
    HAS_OCR = True
except ImportError:
    HAS_OCR = False

try:
    import pyperclip
    HAS_PYPERCLIP = True
except ImportError:
    HAS_PYPERCLIP = False

def _set_process_dpi_aware():
    """
    使进程 Per-Monitor V2 DPI 感知。
    不感知时 pygetwindow（逻辑像素）与 pyautogui/SendInput（物理像素）单位不一致，
    在 125%/150% 缩放下点击会偏。三层降级覆盖 Win10→Win8.1→Vista。
    """
    try:
        import ctypes
        # Windows 10 1703+: PER_MONITOR_AWARE_V2
        try:
            ctx = ctypes.c_void_p(-4)  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
            if ctypes.windll.user32.SetProcessDpiAwarenessContext(ctx):
                return
        except (AttributeError, OSError):
            pass
        # Windows 8.1+: PROCESS_PER_MONITOR_DPI_AWARE
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
            return
        except (AttributeError, OSError):
            pass
        # Vista+: SetProcessDPIAware
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass
    except Exception:
        pass


if HAS_PYAUTOGUI:
    _set_process_dpi_aware()  # 必须在 pyautogui 初始化前调用
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.05

# Tesseract path (backup OCR)
TESSERACT_CMD = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


class WeChatVision:
    """
    Vision-based WeChat automation controller
    Uses screenshot + OCR for reading, HID/pyautogui for writing
    """

    def __init__(self, hwnd: int = 0, label: str = "", hid_device=None):
        if not HAS_PYAUTOGUI:
            raise RuntimeError("pyautogui 未安装，请运行: pip install pyautogui pygetwindow")

        self.hwnd = hwnd
        self.label = label or "WX-Vision"
        self._window = None
        self._ocr = None
        self._last_msg_hash = ""  # For detecting new messages
        self._last_messages: list[dict] = []
        self._last_opened_session: str = ""  # ★ 跟踪当前已打开的会话
        self._last_sent_text: str = ""  # ★ 跟踪最近发送的消息文本
        self._recent_sent_texts: list[str] = []  # ★ 跟踪最近发送的多段消息
        self._hid = hid_device  # HID 硬件键鼠设备

        if self._hid and self._hid.available:
            logger.info("[{}] HID 硬件键鼠已绑定到视觉模式", self.label)
        else:
            self._hid = None
            logger.info("[{}] HID 不可用，使用软件模拟", self.label)

        if HAS_OCR:
            try:
                self._ocr = RapidOCR()
                logger.info("[{}] OCR 引擎已初始化 (RapidOCR)", self.label)
            except Exception as e:
                logger.warning("[{}] RapidOCR 初始化失败: {}", self.label, e)

    def connect(self) -> bool:
        """Connect to WeChat window (non-disruptive, no activation)"""
        try:
            wechat_windows = []
            for w in gw.getAllWindows():
                title = w.title
                if ('微信' in title or 'Weixin' in title or 'WeChat' in title):
                    # 过滤小窗口（登录弹窗等），主窗口通常 > 800x600
                    if w.width > 100 and w.height > 100:
                        wechat_windows.append(w)

            if not wechat_windows:
                logger.error("[{}] 未找到微信窗口", self.label)
                return False

            # 按面积排序，优先最大窗口
            wechat_windows.sort(key=lambda w: w.width * w.height, reverse=True)
            best = wechat_windows[0]

            # 如果最大窗口太小（< 600x400），可能是弹窗，尝试激活主窗口再找
            if best.width < 600 or best.height < 400:
                logger.warning("[{}] 最大微信窗口较小 ({}x{}), 可能是弹窗, 尝试激活主窗口",
                               self.label, best.width, best.height)
                # 尝试用 Win32 查找更大的窗口
                try:
                    import ctypes
                    from ctypes import wintypes
                    user32 = ctypes.windll.user32
                    EnumWindows = user32.EnumWindows
                    GetWindowTextW = user32.GetWindowTextW
                    GetWindowTextLengthW = user32.GetWindowTextLengthW
                    IsWindowVisible = user32.IsWindowVisible
                    GetWindowRect = user32.GetWindowRect
                    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
                    
                    class RECT(ctypes.Structure):
                        _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                                    ("right", ctypes.c_long), ("bottom", ctypes.c_long)]
                    
                    found = []
                    def enum_callback(hwnd, lparam):
                        if IsWindowVisible(hwnd):
                            length = GetWindowTextLengthW(hwnd)
                            if length > 0:
                                buf = ctypes.create_unicode_buffer(length + 1)
                                GetWindowTextW(hwnd, buf, length + 1)
                                title = buf.value
                                if '微信' in title or 'Weixin' in title or 'WeChat' in title:
                                    rect = RECT()
                                    GetWindowRect(hwnd, ctypes.byref(rect))
                                    w_val = rect.right - rect.left
                                    h_val = rect.bottom - rect.top
                                    if w_val > 600 and h_val > 400:
                                        found.append((hwnd, title, w_val, h_val))
                        return True
                    
                    EnumWindows(WNDENUMPROC(enum_callback), 0)
                    if found:
                        logger.info("[{}] Win32找到更大窗口: {} ({}x{})", self.label, found[0][1], found[0][2], found[0][3])
                        # 重新用 pygetwindow 找匹配的
                        for w in gw.getAllWindows():
                            if hasattr(w, '_hWnd') and w._hWnd == found[0][0]:
                                wechat_windows.insert(0, w)
                                best = w
                                break
                except Exception as e:
                    logger.debug("[{}] Win32窗口枚举失败: {}", self.label, e)

            self._window = best
            logger.info("[{}] 找到微信窗口: {} ({}x{})",
                        self.label, self._window.title,
                        self._window.width, self._window.height)

            # Don't activate window or dismiss dialog during connect
            # This avoids triggering WeChat's security check on startup
            # Dialog will be handled lazily when bot needs to interact

            return True

        except Exception as e:
            logger.error("[{}] 连接微信失败: {}", self.label, e)
            return False

    def _activate_window(self):
        """Bring WeChat window to foreground using AttachThreadInput for reliable activation"""
        if not self._window:
            return
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            hwnd = self._window._hWnd

            # 最小化时先恢复，否则 SetForegroundWindow 静默失败
            try:
                IsIconic = user32.IsIconic
                if IsIconic(hwnd):
                    SW_RESTORE = 9
                    user32.ShowWindow(hwnd, SW_RESTORE)
                    time.sleep(0.1)
            except Exception:
                pass

            foreground_hwnd = user32.GetForegroundWindow()
            foreground_thread = user32.GetWindowThreadProcessId(foreground_hwnd, None)
            target_thread = user32.GetWindowThreadProcessId(hwnd, None)
            current_thread = kernel32.GetCurrentThreadId()

            attached = False
            if foreground_thread != target_thread:
                user32.AttachThreadInput(current_thread, foreground_thread, True)
                user32.AttachThreadInput(current_thread, target_thread, True)
                attached = True

            # try/finally 保证即使 SetForegroundWindow 抛异常也会 detach
            try:
                user32.SetForegroundWindow(hwnd)
            finally:
                if attached:
                    try:
                        user32.AttachThreadInput(current_thread, foreground_thread, False)
                        user32.AttachThreadInput(current_thread, target_thread, False)
                    except Exception:
                        pass

            time.sleep(0.3)
        except Exception as e:
            logger.debug("[{}] 窗口激活失败: {}", self.label, e)
            # Fallback to pygetwindow
            try:
                if self._window.isMinimized:
                    self._window.restore()
                self._window.activate()
                time.sleep(0.3)
            except Exception:
                pass

    def _is_wechat_active(self) -> bool:
        """
        Check if WeChat window is the foreground window.
        keybd_event sends input to the foreground window.
        """
        if not self._window:
            return False
        try:
            import ctypes
            user32 = ctypes.windll.user32
            foreground_hwnd = user32.GetForegroundWindow()
            return foreground_hwnd == self._window._hWnd
        except Exception:
            return False

    def _dismiss_login_dialog(self):
        """
        Detect and dismiss the '该账号已登录' (account already logged in) dialog.
        PASSIVE: Does NOT activate the window to avoid triggering security.
        Only takes a screenshot and checks if dialog is present.
        """
        if not self._window:
            return
        try:
            # Don't activate window - just take passive screenshot
            left, top, w, h = self._get_window_rect()
            img = self._screenshot_region(left, top, w, h)

            # Use OCR with bounding boxes to find the dialog and button
            if not (hasattr(self, '_ocr') and self._ocr):
                return

            result, _ = self._ocr(img)
            if not result:
                return

            has_dialog = False
            button_box = None

            for r in result:
                box = r[0]  # [[x1,y1],[x2,y2],[x3,y3],[x4,y4]]
                text = r[1].strip()

                if '该账号已登录' in text or '账号已登录' in text:
                    has_dialog = True

                if text == '我知道了':
                    # Calculate center of the button bounding box
                    xs = [p[0] for p in box]
                    ys = [p[1] for p in box]
                    button_box = (
                        left + (min(xs) + max(xs)) // 2,
                        top + (min(ys) + max(ys)) // 2
                    )

            if has_dialog:
                logger.info("[{}] 检测到'该账号已登录'对话框，正在关闭...", self.label)

                if button_box:
                    # Click precisely on the "我知道了" button
                    self._click(button_box[0], button_box[1])
                else:
                    # Fallback: click center of window
                    self._click(left + w // 2, top + int(h * 0.62))

                time.sleep(1.5)
                logger.info("[{}] 已关闭登录提示对话框", self.label)

                # Re-find the WeChat window since handle may have changed
                self._refresh_window()
        except Exception as e:
            logger.debug("[{}] 关闭登录对话框失败: {}", self.label, e)

    def _refresh_window(self):
        """Re-find the WeChat window (after dialog dismissal or window changes)"""
        try:
            candidates = []
            for w in gw.getAllWindows():
                title = w.title
                if ('微信' in title or 'Weixin' in title or 'WeChat' in title):
                    if w.width > 100 and w.height > 100:
                        candidates.append(w)
            if not candidates:
                logger.warning("[{}] 刷新窗口失败：未找到微信窗口", self.label)
                return False

            # ★ 优先保持当前窗口（避免被弹窗替换）
            largest = max(candidates, key=lambda w: w.width * w.height)
            if self._window:
                # 当前窗口仍在候选列表中且尺寸合理，保持当前窗口
                current_hwnd = self._window._hWnd
                for c in candidates:
                    if c._hWnd == current_hwnd and c.width >= 800 and c.height >= 600:
                        self._window = c  # 更新引用（坐标可能变化）
                        return True
                # 当前窗口不在列表中或尺寸不合理，切换到最大窗口
                if largest.width < 800 or largest.height < 600:
                    logger.warning("[{}] 刷新窗口: 最大窗口太小 {}x{}，可能是弹窗",
                                   self.label, largest.width, largest.height)
            self._window = largest
            logger.info("[{}] 窗口已刷新: {} ({}x{})",
                        self.label, self._window.title,
                        self._window.width, self._window.height)
            return True
        except Exception as e:
            logger.debug("[{}] 刷新窗口失败: {}", self.label, e)
            return False

    def is_connected(self) -> bool:
        """Check if connected"""
        return self._window is not None

    def _get_window_rect(self) -> tuple[int, int, int, int]:
        """(left, top, width, height)"""
        if self._window:
            return (self._window.left, self._window.top,
                    self._window.width, self._window.height)
        return (0, 0, 1000, 750)

    def _screenshot_region(self, left: int, top: int, width: int, height: int):
        """Take screenshot of a specific region"""
        return pyautogui.screenshot(region=(left, top, width, height))

    def _ocr_image(self, img) -> list[tuple[str, float]]:
        """
        Run OCR on image, returns list of (text, confidence)
        """
        if not self._ocr:
            return self._ocr_tesseract(img)

        try:
            result, elapse = self._ocr(img)
            if result:
                return [(r[1], r[2]) for r in result]
            return []
        except Exception as e:
            logger.debug("[{}] OCR failed: {}", self.label, e)
            return self._ocr_tesseract(img)

    def _ocr_tesseract(self, img) -> list[tuple[str, float]]:
        """Fallback: Tesseract OCR"""
        try:
            import pytesseract
            pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD
            text = pytesseract.image_to_string(img, lang='chi_sim+eng')
            lines = [l.strip() for l in text.split('\n') if l.strip()]
            return [(l, 0.8) for l in lines]
        except Exception as e:
            logger.debug("[{}] Tesseract fallback failed: {}", self.label, e)
            return []

    def _click(self, x: int, y: int):
        """
        Simulate mouse click.
        Priority: HID hardware > Win32 SendInput > pyautogui
        """
        # Add random offset to simulate human imprecision (±3 pixels)
        offset_x = random.randint(-3, 3)
        offset_y = random.randint(-3, 3)
        target_x = x + offset_x
        target_y = y + offset_y

        # Random delay before click (human hesitation)
        time.sleep(random.uniform(0.1, 0.4))

        # Try HID hardware click first (anti-detection)
        if self._hid and self._hid.available:
            try:
                logger.info("[{}] HID 点击坐标: ({}, {})", self.label, target_x, target_y)
                self._hid.click(target_x, target_y)
                time.sleep(random.uniform(0.5, 1.5))
                return
            except Exception as e:
                logger.warning("[{}] HID click 失败: {}, 回退到软件模拟", self.label, e)

        # Use Win32 API to send mouse events
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            # 使用虚拟桌面坐标（覆盖所有显示器），副屏点击也能落到正确位置
            SM_XVIRTUALSCREEN = 76
            SM_YVIRTUALSCREEN = 77
            SM_CXVIRTUALSCREEN = 78
            SM_CYVIRTUALSCREEN = 79
            virtual_left = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
            virtual_top = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
            virtual_width = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
            virtual_height = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)

            if virtual_width > 0 and virtual_height > 0:
                norm_x = int(((target_x - virtual_left) / virtual_width) * 65535)
                norm_y = int(((target_y - virtual_top) / virtual_height) * 65535)
            else:
                # 兜底用主显示器尺寸
                norm_x = int((target_x / user32.GetSystemMetrics(0)) * 65535)
                norm_y = int((target_y / user32.GetSystemMetrics(1)) * 65535)

            # Define MOUSEINPUT structure
            class MOUSEINPUT(ctypes.Structure):
                _fields_ = [
                    ("dx", wintypes.LONG),
                    ("dy", wintypes.LONG),
                    ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
                ]

            # Define INPUT union
            class INPUT(ctypes.Structure):
                class _INPUT(ctypes.Union):
                    _fields_ = [("mi", MOUSEINPUT)]
                _anonymous_ = ("_input",)
                _fields_ = [
                    ("type", wintypes.DWORD),
                    ("_input", _INPUT),
                ]

            # Mouse event flags
            MOUSEEVENTF_MOVE = 0x0001
            MOUSEEVENTF_LEFTDOWN = 0x0002
            MOUSEEVENTF_LEFTUP = 0x0004
            MOUSEEVENTF_ABSOLUTE = 0x8000
            MOUSEEVENTF_VIRTUALDESK = 0x4000  # ★ 与 ABSOLUTE 组合后才能跨屏寻址

            # Move mouse to position
            move_input = INPUT()
            move_input.type = 0  # INPUT_MOUSE
            move_input.mi.dx = norm_x
            move_input.mi.dy = norm_y
            move_input.mi.dwFlags = MOUSEEVENTF_VIRTUALDESK | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_MOVE
            move_input.mi.mouseData = 0
            move_input.mi.time = 0
            move_input.mi.dwExtraInfo = ctypes.pointer(ctypes.c_ulong(0))

            # Left down
            down_input = INPUT()
            down_input.type = 0
            down_input.mi.dx = 0
            down_input.mi.dy = 0
            down_input.mi.dwFlags = 0x0002  # MOUSEEVENTF_LEFTDOWN
            down_input.mi.mouseData = 0
            down_input.mi.time = 0
            down_input.mi.dwExtraInfo = ctypes.pointer(ctypes.c_ulong(0))

            # Left up
            up_input = INPUT()
            up_input.type = 0
            up_input.mi.dx = 0
            up_input.mi.dy = 0
            up_input.mi.dwFlags = 0x0004  # MOUSEEVENTF_LEFTUP
            up_input.mi.mouseData = 0
            up_input.mi.time = 0
            up_input.mi.dwExtraInfo = ctypes.pointer(ctypes.c_ulong(0))

            # Send inputs
            user32.SendInput(1, ctypes.pointer(move_input), ctypes.sizeof(INPUT))
            time.sleep(random.uniform(0.05, 0.15))  # Human-like delay between move and click
            user32.SendInput(1, ctypes.pointer(down_input), ctypes.sizeof(INPUT))
            time.sleep(random.uniform(0.02, 0.08))  # Brief hold
            user32.SendInput(1, ctypes.pointer(up_input), ctypes.sizeof(INPUT))

        except Exception as e:
            # Fallback to pyautogui if Win32 API fails
            logger.debug("[{}] Win32 click failed, using pyautogui: {}", self.label, e)
            pyautogui.click(target_x, target_y)

        # Random delay after click (human reaction time)
        time.sleep(random.uniform(0.5, 1.5))

    # HID key name mapping (lowercase -> PascalCase expected by DLL)
    _HID_KEY_MAP = {
        'enter': 'Enter', 'escape': 'Esc', 'esc': 'Esc', 'tab': 'Tab',
        'down': 'Down', 'up': 'Up', 'left': 'Left', 'right': 'Right',
        'space': 'Space', 'backspace': 'Backspace', 'delete': 'Delete',
        'ctrl': 'Ctrl', 'alt': 'Alt', 'shift': 'Shift',
        'home': 'Home', 'end': 'End', 'pageup': 'Page Up', 'pagedown': 'Page Down',
        'insert': 'Insert', 'printscreen': 'Print Screen',
    }

    def _send_key(self, key: str):
        """
        Send a single key press.
        Priority: HID hardware > keybd_event API > pyautogui
        """
        # Try HID hardware key press first (anti-detection)
        if self._hid and self._hid.available:
            try:
                # Map key name to HID DLL expected format
                hid_key = self._HID_KEY_MAP.get(key.lower(), key)
                self._hid.key_press(hid_key)
                return
            except Exception as e:
                logger.debug("[{}] HID key_press failed: {}, fallback to software", self.label, e)

        # Fallback to keybd_event API
        try:
            import ctypes

            key_map = {
                'enter': 0x0D, 'escape': 0x1B, 'tab': 0x09,
                'down': 0x28, 'up': 0x26, 'left': 0x25, 'right': 0x27,
                'space': 0x20, 'backspace': 0x08, 'delete': 0x2E,
                'ctrl': 0x11, 'alt': 0x12, 'shift': 0x10,
            }

            vk_code = key_map.get(key.lower(), 0)
            if vk_code == 0:
                if len(key) == 1:
                    vk_code = ord(key.upper())
                else:
                    pyautogui.press(key)
                    return

            user32 = ctypes.windll.user32
            scan_code = user32.MapVirtualKeyW(vk_code, 0)

            # KEYEVENTF_EXTENDEDKEY = 0x0001 for extended keys
            # keybd_event(bVk, bScan, dwFlags, dwExtraInfo)
            user32.keybd_event(vk_code, scan_code, 0, 0)  # Key down
            time.sleep(random.uniform(0.03, 0.08))
            user32.keybd_event(vk_code, scan_code, 0x0002, 0)  # Key up (KEYEVENTF_KEYUP)

        except Exception as e:
            logger.debug("[{}] keybd_event failed: {}", self.label, e)
            pyautogui.press(key)

    def _send_key_combo(self, modifier: str, key: str):
        """
        Send key combination (e.g. Ctrl+V).
        Priority: HID hardware > keybd_event API > pyautogui
        """
        # Try HID hardware first
        if self._hid and self._hid.available:
            try:
                mod_key = self._HID_KEY_MAP.get(modifier.lower(), modifier)
                main_key = self._HID_KEY_MAP.get(key.lower(), key)
                self._hid.key_down(mod_key)
                time.sleep(random.uniform(0.03, 0.08))
                self._hid.key_press(main_key)
                time.sleep(random.uniform(0.03, 0.08))
                self._hid.key_up(mod_key)
                return
            except Exception as e:
                logger.debug("[{}] HID combo failed: {}, fallback to keybd_event", self.label, e)

        # Fallback to keybd_event
        try:
            import ctypes
            mod_map = {'ctrl': 0x11, 'alt': 0x12, 'shift': 0x10}
            key_map = {
                'v': 0x56, 'c': 0x43, 'x': 0x58, 'a': 0x41, 'z': 0x5A,
                'enter': 0x0D, 'tab': 0x09,
            }
            mod_vk = mod_map.get(modifier.lower(), 0x11)
            key_vk = key_map.get(key.lower(), ord(key.upper()) if len(key) == 1 else 0)
            user32 = ctypes.windll.user32
            mod_sc = user32.MapVirtualKeyW(mod_vk, 0)
            key_sc = user32.MapVirtualKeyW(key_vk, 0)
            # Press modifier
            user32.keybd_event(mod_vk, mod_sc, 0, 0)
            time.sleep(random.uniform(0.03, 0.06))
            # Press + release main key
            user32.keybd_event(key_vk, key_sc, 0, 0)
            time.sleep(random.uniform(0.03, 0.06))
            user32.keybd_event(key_vk, key_sc, 0x0002, 0)
            # Release modifier
            user32.keybd_event(mod_vk, mod_sc, 0x0002, 0)
        except Exception as e:
            logger.debug("[{}] keybd_event combo failed: {}, fallback to pyautogui", self.label, e)
            pyautogui.hotkey(modifier, key)

    def _type_text(self, text: str):
        """
        Type text.
        - ASCII (仅英文/数字): HID hardware > keybd_event API 逐字符
        - 中文等非ASCII: 跳过 HID（HKMOutputString 不支持中文），
          直接用剪贴板 + keybd_event Ctrl+V（底层安全，与测试脚本一致）
        """
        is_ascii = all(ord(c) < 128 for c in text)

        # ── 中文路径：跳过 HID，剪贴板 + pyautogui.hotkey Ctrl+V（测试验证通过） ──
        # pyautogui.hotkey 底层也是 keybd_event，时序与测试脚本完全一致
        if not is_ascii:
            if HAS_PYPERCLIP:
                pyperclip.copy(text)
                time.sleep(random.uniform(0.4, 0.8))
                pyautogui.hotkey('ctrl', 'v')
                time.sleep(random.uniform(0.3, 0.6))
            else:
                for char in text:
                    if ord(char) < 128:
                        self._send_key(char)
                    time.sleep(random.uniform(0.1, 0.2))
            time.sleep(random.uniform(0.8, 1.5))
            return

        # ── ASCII 路径：HID 优先 ──
        if self._hid and self._hid.available:
            try:
                self._hid.type_text(text)
                return
            except Exception as e:
                logger.debug("[{}] HID type_text failed: {}, fallback to software", self.label, e)

        # ASCII 降级：逐字符 keybd_event
        for char in text:
            self._send_key(char)
            time.sleep(random.uniform(0.12, 0.25))
        time.sleep(random.uniform(0.8, 1.5))

    def _press_enter(self):
        time.sleep(random.uniform(0.4, 1.0))
        self._send_key('enter')
        time.sleep(random.uniform(0.6, 1.5))

    def _press_escape(self):
        time.sleep(random.uniform(0.4, 1.0))
        self._send_key('escape')
        time.sleep(random.uniform(0.7, 1.8))

    # ── Region calculations ────────────────────────────────

    def _session_list_region(self) -> tuple[int, int, int, int]:
        """Left panel session list region (left, top, width, height)"""
        left, top, w, h = self._get_window_rect()
        # Session list is the left ~28% of the window, below search bar
        region_left = left + int(w * 0.02)
        region_top = top + int(h * 0.10)
        region_width = int(w * 0.26)
        region_height = int(h * 0.88)
        return (region_left, region_top, region_width, region_height)

    def _chat_area_region(self) -> tuple[int, int, int, int]:
        """Chat message area region (right panel, above input box)"""
        left, top, w, h = self._get_window_rect()
        region_left = left + int(w * 0.30)
        region_top = top + int(h * 0.08)
        region_width = int(w * 0.68)
        # 扩展高度：65% 覆盖更多消息，避免新消息截断
        region_height = int(h * 0.65)
        return (region_left, region_top, region_width, region_height)

    def _input_box_region(self) -> tuple[int, int, int, int]:
        """Input box region (right panel, bottom area)"""
        left, top, w, h = self._get_window_rect()
        region_left = left + int(w * 0.30)
        region_top = top + int(h * 0.68)
        region_width = int(w * 0.68)
        region_height = int(h * 0.25)
        return (region_left, region_top, region_width, region_height)

    def _search_box_pos(self) -> tuple[int, int]:
        left, top, w, h = self._get_window_rect()
        return (left + int(w * 0.14), top + int(h * 0.06))

    def _search_result_pos(self) -> tuple[int, int]:
        left, top, w, h = self._get_window_rect()
        return (left + int(w * 0.14), top + int(h * 0.18))

    def _chat_input_pos(self) -> tuple[int, int]:
        """
        动态定位输入框：截图整个窗口，OCR找"发送"按钮，从它的位置按比例推算输入框。
        不同分辨率/窗口大小均可工作。找不到时回退到固定比例。
        """
        left, top, w, h = self._get_window_rect()

        try:
            if not self._ocr:
                return (left + int(w * 0.64), top + int(h * 0.85))

            # 截图整个窗口
            img = pyautogui.screenshot(region=(left, top, w, h))
            result, _ = self._ocr(img)

            # 收集底部区域的 OCR 文本（用于调试）
            bottom_texts = []
            if result:
                for r in result:
                    text = r[1].strip() if len(r) > 1 else ''
                    box = r[0]
                    ys = [p[1] for p in box]
                    avg_y = sum(ys) / len(ys)
                    if avg_y > h * 0.8:  # 底部 20% 区域
                        bottom_texts.append(text)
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

                        logger.info("[{}] 动态定位输入框: ({}, {}) [发送按钮 ({},{})-({},{}) h={}]",
                                    self.label, inp_x, inp_y,
                                    int(btn_left), int(btn_top), int(btn_right), int(btn_bottom), int(btn_h))
                        return (inp_x, inp_y)

            logger.info("[{}] OCR未找到发送按钮, 底部文本: {}, 回退固定比例",
                        self.label, bottom_texts[:5])
        except Exception as e:
            logger.debug("[{}] 动态定位输入框失败: {}, 使用固定比例", self.label, e)

        # 回退：固定比例
        logger.debug("[{}] 使用固定比例定位输入框", self.label)
        return (left + int(w * 0.64), top + int(h * 0.85))

    # ── Public API ─────────────────────────────────────────

    def get_session_list(self) -> list[str]:
        """Get session list from left panel via OCR (no window activation)"""
        if not self.is_connected():
            return []
        try:
            # Don't activate window for read-only OCR — reduces security triggers
            region = self._session_list_region()
            img = self._screenshot_region(*region)
            ocr_results = self._ocr_image(img)
            sessions = []
            for text, conf in ocr_results:
                text = text.strip()
                if text and len(text) >= 1 and len(text) <= 30:
                    # Filter out timestamps and noise
                    if not self._is_timestamp(text):
                        sessions.append(text)
            logger.debug("[{}] OCR session list: {} items", self.label, len(sessions))
            return sessions
        except Exception as e:
            logger.error("[{}] 获取会话列表失败: {}", self.label, e)
            return []

    def _is_timestamp(self, text: str) -> bool:
        """Check if text looks like a timestamp or dialog button text"""
        import re
        # Match patterns like "18:02", "09:37", "昨天", "星期一" etc.
        if re.match(r'^\d{1,2}:\d{2}$', text):
            return True
        if text in ('昨天', '前天', '星期一', '星期二', '星期三', '星期四',
                    '星期五', '星期六', '星期日', '周六', '周日'):
            return True
        # Filter out dialog button texts that could be mistaken for session names
        if text in ('我知道了', '确定', '取消', '关闭', '好的', '知道了'):
            return True
        return False

    def open_session(self, name: str) -> bool:
        """Open a specific session by searching and OCR-clicking the exact match"""
        if not self.is_connected():
            return False
        if self._is_timestamp(name):
            logger.debug("[{}] 拒绝打开对话框文本作为会话: {}", self.label, name)
            return False

        # ★ 核心优化：如果已经在目标会话，跳过整个搜索流程
        # send_message后微信已经在正确的聊天窗口，不需要重新搜索
        if name == self._last_opened_session:
            logger.info("[{}] 会话已打开: {} (跳过搜索)", self.label, name)
            self._activate_window()
            time.sleep(0.2)
            return True

        # ★ 切换到新会话时清空已发送文本缓存
        self._recent_sent_texts = []
        self._last_sent_text = ""

        try:
            # Activate WeChat window
            self._activate_window()
            time.sleep(0.2)

            # Click search box
            search_x, search_y = self._search_box_pos()
            pyautogui.click(search_x, search_y)
            time.sleep(0.2)

            # 输入联系人名 — 先清空再粘贴，确保每次搜索都重新触发
            if HAS_PYPERCLIP:
                pyperclip.copy(name)
                time.sleep(0.05)
                pyautogui.hotkey('ctrl', 'a')
                time.sleep(0.05)
                pyautogui.press('backspace')  # ★ 清空搜索框，确保文本变化触发搜索
                time.sleep(0.05)
                pyautogui.hotkey('ctrl', 'v')
                time.sleep(0.1)
            time.sleep(0.3)  # 等搜索结果出现

            # ── OCR 精确定位搜索结果 ──
            left, top, w, h = self._get_window_rect()
            result_region = (
                left + int(w * 0.02),
                top + int(h * 0.10),
                int(w * 0.26),
                int(h * 0.40),
            )
            result_img = self._screenshot_region(*result_region)

            clicked = False
            if self._ocr:
                try:
                    ocr_raw, _ = self._ocr(result_img)
                    if ocr_raw:
                        best_box = None
                        best_text = ""
                        best_score = -1
                        for r in ocr_raw:
                            box = r[0]
                            text = r[1].strip()
                            if name not in text:
                                continue
                            if text == name:
                                score = 100
                            elif text.startswith(name):
                                score = 80
                            else:
                                score = 50
                            if score > best_score or (score == best_score and len(text) < len(best_text)):
                                best_score = score
                                best_box = box
                                best_text = text

                        if best_box:
                            xs = [p[0] for p in best_box]
                            ys = [p[1] for p in best_box]
                            click_x = result_region[0] + (min(xs) + max(xs)) // 2
                            click_y = result_region[1] + (min(ys) + max(ys)) // 2
                            pyautogui.click(click_x, click_y)
                            clicked = True
                            logger.info("[{}] OCR定位: '{}' score={} -> ({}, {})",
                                        self.label, best_text, best_score, click_x, click_y)
                except Exception:
                    pass

            if not clicked:
                result_x, result_y = self._search_result_pos()
                pyautogui.click(result_x, result_y)

            time.sleep(0.15)

            # ★ 关闭搜索面板：清空搜索框 → OCR点侧栏会话
            # 1) 清空搜索文字让面板收起
            search_x, search_y = self._search_box_pos()
            pyautogui.click(search_x, search_y)
            time.sleep(0.1)
            pyautogui.hotkey('ctrl', 'a')
            time.sleep(0.05)
            pyautogui.press('backspace')
            time.sleep(0.3)  # 等搜索面板收起

            # 2) OCR定位侧栏中的会话名并点击
            left, top, w, h = self._get_window_rect()
            sidebar_region = (
                left + int(w * 0.02),
                top + int(h * 0.10),
                int(w * 0.26),
                int(h * 0.60),
            )
            sidebar_img = self._screenshot_region(*sidebar_region)
            sidebar_clicked = False
            if self._ocr:
                try:
                    ocr_raw2, _ = self._ocr(sidebar_img)
                    if ocr_raw2:
                        for r in ocr_raw2:
                            box = r[0]
                            text = r[1].strip()
                            if name in text:
                                xs = [p[0] for p in box]
                                ys = [p[1] for p in box]
                                sx = sidebar_region[0] + (min(xs) + max(xs)) // 2
                                sy = sidebar_region[1] + (min(ys) + max(ys)) // 2
                                pyautogui.click(sx, sy)
                                sidebar_clicked = True
                                logger.info("[{}] 侧栏点击: '{}' -> ({}, {})",
                                            self.label, text, sx, sy)
                                break
                except Exception:
                    pass

            # 3) 降级：双击聊天区中心
            if not sidebar_clicked:
                chat_center_x = left + int(w * 0.64)
                chat_center_y = top + int(h * 0.55)
                pyautogui.click(chat_center_x, chat_center_y)
                time.sleep(0.15)
                pyautogui.click(chat_center_x, chat_center_y)

            time.sleep(0.2)

            # ★ OCR 和侧栏都没定位到时，做一次完成性校验：是否真有"发送"按钮
            if not (clicked or sidebar_clicked):
                if not self._check_chat_open():
                    logger.warning("[{}] open_session: 兜底双击后仍未检测到聊天窗口 [{}]",
                                   self.label, name)
                    return False

            # 记录已打开的会话名
            self._last_opened_session = name
            logger.info("[{}] 打开会话: {} (OCR定位搜索法, clicked={}, sidebar={})",
                        self.label, name, clicked, sidebar_clicked)
            return True
        except Exception as e:
            logger.error("[{}] 打开会话失败 [{}]: {}", self.label, name, e)
            return False

    def _normalize_for_match(self, text: str) -> str:
        """Normalize text for fuzzy matching: strip punctuation, whitespace, normalize unicode"""
        import unicodedata
        # Normalize unicode (full-width to half-width, etc.)
        text = unicodedata.normalize('NFKC', text)
        # Remove all non-alphanumeric, non-CJK characters
        result = []
        for ch in text:
            if '\u4e00' <= ch <= '\u9fff' or '\u3400' <= ch <= '\u4dbf':
                result.append(ch)  # CJK
            elif ch.isalnum():
                result.append(ch.lower())  # alphanumeric
        return ''.join(result)

    def get_latest_messages(self, count: int = 5) -> list[dict]:
        """
        Get latest messages from current chat via OCR (no window activation)
        Returns: [{"sender": "", "content": "...", "is_self": False, "type": "text", "_raw": None}]
        """
        if not self.is_connected():
            return []
        try:
            # Don't activate window for read-only OCR
            region = self._chat_area_region()
            img = self._screenshot_region(*region)
            _, img_h = img.size

            # ★ 使用带位置信息的原始 OCR 结果，通过 x 坐标区分发送者
            # 微信：自己的消息在右侧，对方的消息在左侧
            # 聊天区宽度 0.68w，从 0.30w 开始
            # 分界线大约在 50% 位置：>50% = 自己，<=50% = 对方
            mid_x_ratio = 0.50
            img_w = img.size[0]
            threshold_x = int(img_w * mid_x_ratio)

            raw_results = []
            if self._ocr:
                try:
                    ocr_raw, _ = self._ocr(img)
                    if ocr_raw:
                        raw_results = ocr_raw
                except Exception:
                    pass

            if not raw_results:
                return self._last_messages

            messages = []
            for r in raw_results:
                box = r[0]
                text = r[1].strip()
                if not text or len(text) < 1:
                    continue
                if self._is_timestamp(text):
                    continue

                # ★ 用 bounding box 中心 x 坐标判断是否为自己发的消息
                xs = [p[0] for p in box]
                center_x = (min(xs) + max(xs)) // 2
                is_self = center_x > threshold_x

                # ★ 额外检查：如果消息文本匹配 bot 最近发送的文本，标记为自己
                if not is_self and self._recent_sent_texts and len(text) >= 3:
                    norm_text = self._normalize_for_match(text)
                    for sent in self._recent_sent_texts:
                        norm_sent = self._normalize_for_match(sent)
                        if norm_text and norm_sent and norm_text in norm_sent:
                            is_self = True
                            logger.debug("[{}] 匹配已发送文本标记为self: '{}'", self.label, text[:30])
                            break

                messages.append({
                    "sender": "",
                    "content": text,
                    "is_self": is_self,
                    "type": "text",
                    "_raw": None,
                })

            # Update cache
            msg_hash = hashlib.md5(str(messages).encode()).hexdigest()
            if msg_hash != self._last_msg_hash:
                self._last_msg_hash = msg_hash
                self._last_messages = messages[-count:]
                self_msgs = sum(1 for m in self._last_messages if m['is_self'])
                logger.debug("[{}] OCR messages: {} items ({} 条自己的)",
                             self.label, len(messages), self_msgs)

            return self._last_messages
        except Exception as e:
            logger.error("[{}] 获取消息失败: {}", self.label, e)
            return self._last_messages

    def _check_chat_open(self) -> bool:
        """检查当前聊天是否已打开（查找发送按钮）"""
        try:
            left, top, w, h = self._get_window_rect()
            img = pyautogui.screenshot(region=(left, top, w, h))
            result, _ = self._ocr(img)
            if result:
                for r in result:
                    text = r[1].strip() if len(r) > 1 else ''
                    if '发送' in text:
                        return True
            return False
        except Exception:
            return False

    def _click_sidebar_session(self, name: str) -> bool:
        """直接点击侧栏中的会话名"""
        try:
            left, top, w, h = self._get_window_rect()
            # 只扫描侧栏区域
            sidebar_region = (
                left + int(w * 0.02),
                top + int(h * 0.10),
                int(w * 0.26),
                int(h * 0.70),
            )
            sidebar_img = self._screenshot_region(*sidebar_region)
            if self._ocr:
                ocr_raw, _ = self._ocr(sidebar_img)
                if ocr_raw:
                    for r in ocr_raw:
                        text = r[1].strip()
                        if name in text:
                            box = r[0]
                            xs = [p[0] for p in box]
                            ys = [p[1] for p in box]
                            sx = sidebar_region[0] + (min(xs) + max(xs)) // 2
                            sy = sidebar_region[1] + (min(ys) + max(ys)) // 2
                            logger.info("[{}] 侧栏重点击: '{}' -> ({}, {})",
                                        self.label, text, sx, sy)
                            pyautogui.click(sx, sy)
                            return True
            return False
        except Exception as e:
            logger.debug("[{}] 侧栏点击失败: {}", self.label, e)
            return False

    def send_message(self, text: str) -> bool:
        """Send message in current chat"""
        if not self.is_connected():
            return False

        try:
            # Activate WeChat window
            self._activate_window()
            time.sleep(0.15)

            # ★ 先验证聊天是否打开（查找发送按钮）
            left, top, w, h = self._get_window_rect()
            send_found = self._check_chat_open()
            if not send_found and self._last_opened_session:
                logger.warning("[{}] 聊天未打开，尝试重新打开会话: {}", self.label, self._last_opened_session)
                # 直接点击侧栏中的会话名
                self._click_sidebar_session(self._last_opened_session)
                time.sleep(0.5)
                send_found = self._check_chat_open()
                if not send_found:
                    # 用 open_session 完整流程重试（先清除缓存强制重新搜索）
                    logger.warning("[{}] 侧栏点击未生效，重新执行 open_session", self.label)
                    session_name = self._last_opened_session
                    self._last_opened_session = None
                    self.open_session(session_name)
                    time.sleep(0.5)

            # Click input box
            inp_x, inp_y = self._chat_input_pos()
            pyautogui.click(inp_x, inp_y)
            time.sleep(0.15)

            # 剪贴板 Ctrl+V
            if HAS_PYPERCLIP:
                pyperclip.copy(text)
                time.sleep(0.05)
                pyautogui.hotkey('ctrl', 'v')
                time.sleep(0.1)
            else:
                self._type_text(text)

            time.sleep(0.05)

            # Press Enter
            pyautogui.press('enter')
            time.sleep(0.15)

            # ★ 记录发送的文本（用于下次 OCR 过滤）
            self._last_sent_text = text
            self._recent_sent_texts.append(text)
            if len(self._recent_sent_texts) > 5:
                self._recent_sent_texts = self._recent_sent_texts[-5:]
            logger.info("[{}] 发送消息: {} (pyautogui)", self.label, text[:50])
            return True
        except Exception as e:
            logger.error("[{}] 发送消息失败: {}", self.label, e)
            return False

    def get_friend_list(self) -> list[str]:
        """Get friend list - limited in vision mode"""
        logger.debug("[{}] 视觉模式获取好友列表 (功能受限)", self.label)
        return []

    # ★ 会话名验证：用结构性规则（长度/标点/数字/单位）代替关键字黑名单
    # 旧实现维护了一份新闻标题关键词，每次微信改版/换头条都要补，太脆弱
    def _is_valid_session_name(self, name: str) -> bool:
        """判断文本是否为有效的会话名（排除新闻标题、消息预览等）"""
        if not name or len(name) < 2:
            return False

        # 1. 过长文本不像会话名（人名通常 ≤10字，群名通常 ≤20字）
        if len(name) > 16:
            return False

        import re
        # 2. 数字 + 中文计量单位（30日 / 11只 / 5万 / 3亿 / 18:44 等）→ 多半是新闻
        if re.search(r'\d+[日月只万亿股]', name):
            return False
        if re.search(r'\d+:\d+', name):
            return False

        # 3. 含 4+ 位纯数字（年份/金额）→ 新闻预览
        if re.search(r'\d{4,}', name):
            return False

        # 4. 含中文标点 且 长度 > 6 → 句子片段而非昵称
        if len(name) > 6 and any(c in name for c in '，。！？、；：…'):
            return False

        # 5. 含 ASCII 句号点+空格 或 " - "（英文新闻预览）
        if '. ' in name or ' - ' in name:
            return False

        return True

    def get_all_unread_sessions(self) -> list[str]:
        """
        Detect unread sessions by scanning for red badge pixels in the left panel.
        WeChat shows red circular badges with white text for unread counts.
        Only returns sessions that actually have visible unread badges.
        """
        if not self.is_connected():
            return []
        try:
            # Don't activate window for read-only badge scanning
            region = self._session_list_region()
            img = self._screenshot_region(*region)
            pixels = img.load()
            w, h = img.size

            # Scan for red badge pixels (WeChat unread badges are bright red)
            # Red badge: R > 180, G < 100, B < 100
            red_rows = []
            step = 2  # scan every 2nd pixel for speed
            for y in range(0, h, step):
                for x in range(0, w, step):
                    r, g, b = pixels[x, y][:3]
                    if r > 180 and g < 100 and b < 100:
                        red_rows.append(y)
                        break  # one red pixel per row is enough

            if not red_rows:
                return []

            # Group consecutive red rows into clusters
            clusters = []
            cluster_start = red_rows[0]
            prev = red_rows[0]
            for ry in red_rows[1:]:
                if ry - prev > step * 3:
                    clusters.append((cluster_start + prev) // 2)
                    cluster_start = ry
                prev = ry
            clusters.append((cluster_start + prev) // 2)

            # OCR the full session list to get names
            ocr_results = self._ocr_image(img)
            sessions = []
            for text, conf in ocr_results:
                text = text.strip()
                if text and len(text) >= 2 and len(text) <= 30:
                    if not self._is_timestamp(text) and not text.isdigit():
                        sessions.append(text)

            # Match red badge clusters to session names by vertical position
            # Use OCR positions to map names to y-coordinates
            unread = []
            if hasattr(self, '_ocr') and self._ocr:
                # Re-run OCR with position info to get y-coordinates
                result, _ = self._ocr(img)
                if result:
                    name_y_positions = []
                    for r in result:
                        box = r[0]  # bounding box [[x1,y1],[x2,y2],[x3,y3],[x4,y4]]
                        text = r[1].strip()
                        if text and len(text) >= 2 and len(text) <= 30 and not self._is_timestamp(text) and not text.isdigit():
                            avg_y = sum(p[1] for p in box) / 4
                            avg_x = sum(p[0] for p in box) / 4
                            name_y_positions.append((text, avg_y, avg_x))

                    # For each red cluster, find the session name
                    # ★ 会话名在角标旁边（y相近）且在侧栏最左侧（x最小）
                    # 先按 y 接近度排序，再用 x 最小作为二级排序
                    for cluster_y in clusters:
                        # 找同一水平区域内的所有文本（±h*0.08，更紧的区域）
                        same_row = [(name, name_y, avg_x, abs(cluster_y - name_y))
                                    for name, name_y, avg_x in name_y_positions
                                    if abs(cluster_y - name_y) < h * 0.08]
                        
                        if same_row:
                            # 在相近 y 的文本中，优先选 y 最接近角标的；
                            # y 距离相同时选 x 最小的（会话名在最左边）
                            # 用加权得分: y距离 * 2 + x距离
                            min_x = min(t[2] for t in same_row)
                            best = min(same_row, key=lambda t: t[3] * 2 + (t[2] - min_x))
                            best_match = best[0]
                        else:
                            # 回退：找 y 最近的
                            best_match = None
                            best_dist = float('inf')
                            for name, name_y, _ in name_y_positions:
                                dist = abs(cluster_y - name_y)
                                if dist < best_dist:
                                    best_dist = dist
                                    best_match = name
                            if best_dist >= h * 0.12:
                                best_match = None

                        if best_match and best_match not in unread:
                            unread.append(best_match)

            logger.debug("[{}] Unread sessions (badge detected): {}", self.label, unread)

            # ★ 过滤非会话名（新闻标题、消息预览等）
            unread = [name for name in unread if self._is_valid_session_name(name)]
            logger.debug("[{}] 过滤后未读会话: {}", self.label, unread)
            return unread
        except Exception as e:
            err_msg = str(e)
            if '1400' in err_msg or '无效的窗口句柄' in err_msg:
                # Window handle became invalid, try to refresh
                logger.warning("[{}] 窗口句柄失效，尝试刷新...", self.label)
                if self._refresh_window():
                    return []  # Return empty this time, next poll will work
            logger.error("[{}] 获取未读会话失败: {}", self.label, e)
            return []

    def search_and_send_message(self, contact_name: str, message: str) -> bool:
        """Search for contact and send message"""
        if not self.is_connected():
            return False

        # Check if WeChat window is active
        if not self._is_wechat_active():
            logger.debug("[{}] 微信不是活动窗口，跳过发送", self.label)
            return False

        try:
            # Don't activate window - assume it's already active
            time.sleep(random.uniform(0.3, 0.6))

            # Search for contact — 用 pyautogui
            sx, sy = self._search_box_pos()
            pyautogui.click(sx, sy)
            time.sleep(random.uniform(0.3, 0.6))

            if HAS_PYPERCLIP:
                pyperclip.copy(contact_name)
                time.sleep(random.uniform(0.15, 0.3))
                pyautogui.hotkey('ctrl', 'a')
                time.sleep(random.uniform(0.1, 0.2))
                pyautogui.hotkey('ctrl', 'v')
            else:
                self._type_text(contact_name)
            time.sleep(random.uniform(1.2, 2.0))

            # Click first result — 用 pyautogui
            rx, ry = self._search_result_pos()
            pyautogui.click(rx, ry)
            time.sleep(random.uniform(0.8, 1.5))

            # Click input box — 用 pyautogui
            ix, iy = self._chat_input_pos()
            pyautogui.click(ix, iy)
            time.sleep(random.uniform(0.2, 0.4))

            # Type and send message
            if HAS_PYPERCLIP:
                pyperclip.copy(message)
                time.sleep(random.uniform(0.2, 0.4))
                pyautogui.hotkey('ctrl', 'v')
            else:
                self._type_text(message)
            time.sleep(random.uniform(0.1, 0.2))
            pyautogui.press('enter')

            logger.info("[{}] 成功发送消息给 {}: {}",
                        self.label, contact_name, message[:50])
            return True
        except Exception as e:
            logger.error("[{}] 搜索发送消息失败 [{}]: {}",
                         self.label, contact_name, e)
            return False

    def save_image(self, msg_raw) -> Optional[str]:
        """Save image - not supported in vision mode"""
        logger.warning("[{}] 视觉模式暂不支持保存图片", self.label)
        return None

    def has_unread(self, session_name: str) -> bool:
        """Check if session has unread messages"""
        unread = self.get_all_unread_sessions()
        return session_name in unread
