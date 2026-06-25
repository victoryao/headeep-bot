"""
无涯键鼠盒子驱动（WuyaHid）
通过 wyhkm.dll 控制硬件模拟键盘鼠标操作，降低微信自动化检测风险

无涯盒子不是串口设备，而是 USB HID 设备，通过 wyhkm.dll 标准 DLL 接口控制。
在操作系统层面与真人操作键盘鼠标无异，大幅降低软件检测风险。

使用方法:
  1. 将 wyhkm.dll（32位或64位，与 Python 位数一致）放到程序目录或系统路径
  2. 在 settings.yaml 中配置 VID 和 PID（用"无涯键鼠盒子查看器"工具查看）
  3. 程序启动时自动检测设备并连接

即插即用:
  - 启动时自动搜索设备
  - 未找到时降级到软件操作（wxauto）
  - 后台线程定时重检，支持热插拔

参考文档: 无涯键鼠盒子模块V5.00说明.chm
"""
from __future__ import annotations

import ctypes
import os
import platform
import sys
import threading
import time
from typing import Optional

from loguru import logger


# ── 虚拟键码表（Windows Virtual-Key Codes，与无涯盒子一致）──────────────
VK = {
    'Backspace': 8, 'Tab': 9, 'Enter': 13,
    'Shift': 16, 'Ctrl': 17, 'Alt': 18,
    'Pause': 19, 'Caps Lock': 20, 'Esc': 27,
    'Space': 32,
    'Page Up': 33, 'Page Down': 34, 'End': 35, 'Home': 36,
    'Left': 37, 'Up': 38, 'Right': 39, 'Down': 40,
    'Print Screen': 44, 'Insert': 45, 'Delete': 46,
}
# 数字 0-9
for _i, _c in enumerate('0123456789'):
    VK[_c] = 48 + _i
# 字母 A-Z
for _i, _c in enumerate('ABCDEFGHIJKLMNOPQRSTUVWXYZ'):
    VK[_c] = 65 + _i
# 小键盘
for _i in range(10):
    VK[f'Num {_i}'] = 96 + _i
# 功能键 F1-F12
for _i in range(12):
    VK[f'F{_i + 1}'] = 112 + _i
# 左右修饰键
VK.update({
    'Left Shift': 160, 'Right Shift': 161,
    'Left Ctrl': 162, 'Right Ctrl': 163,
    'Left Alt': 164, 'Right Alt': 165,
    'Left Win': 91, 'Right Win': 92,
})
# 符号键
VK.update({
    ';': 186, '=': 187, ',': 188, '-': 189,
    '.': 190, '/': 191, '`': 192,
    '[': 219, '\\': 220, ']': 221, "'": 222,
})


class WuyaHidDevice:
    """
    无涯键鼠盒子控制器

    通过 wyhkm.dll 标准 DLL 接口控制硬件键鼠盒子。
    所有键鼠操作由硬件完成，操作系统视角与真人操作无异。

    用法:
        hid = WuyaHidDevice(vid=0x1234, pid=0xABCD)
        if hid.available:
            hid.click(500, 300)
            hid.type_text("你好世界")
    """

    def __init__(
        self,
        vid: int = 0,
        pid: int = 0,
        dll_path: str = "",
        scan_interval: int = 30,
        auto_detect: bool = True,
        mouse_offset: int = 3,
        string_mode: int = 1,
    ):
        """
        Args:
            vid: USB 制造商 ID（用"无涯键鼠盒子查看器"查看）
            pid: USB 产品 ID（用"无涯键鼠盒子查看器"查看）
            dll_path: wyhkm.dll 路径，空字符串=自动搜索
            scan_interval: 后台重检间隔（秒），支持热插拔
            auto_detect: 是否启用后台自动检测线程
            mouse_offset: 鼠标坐标随机偏移量（模拟真人，0=不偏移）
            string_mode: 字符串输出模式（0=ANSI, 1=Unicode, 2=ANSI手动, 3=Unicode手动）
        """
        self._vid = vid
        self._pid = pid
        self._dll_path = dll_path
        self._scan_interval = scan_interval
        self._auto_detect = auto_detect
        self._mouse_offset = mouse_offset
        self._string_mode = string_mode

        self._dll: Optional[ctypes.CDLL] = None
        self._dev_handle: Optional[int] = None
        self._lock = threading.Lock()
        self._available = False
        self._device_info = ""

        # 仅支持 Windows
        if platform.system() != 'Windows':
            logger.debug("HID: 无涯盒子仅支持 Windows 系统")
            return

        # 加载 DLL
        if not self._load_dll():
            return

        # 首次连接
        self._try_connect()

        # 后台检测线程（热插拔支持）
        if auto_detect:
            t = threading.Thread(
                target=self._scan_loop, name="wuya-hid-scan", daemon=True
            )
            t.start()

    # ── DLL 加载 ──────────────────────────────────────

    def _load_dll(self) -> bool:
        """加载 wyhkm.dll"""
        search_paths = []

        # 1. 配置指定路径
        if self._dll_path and os.path.isfile(self._dll_path):
            search_paths.append(self._dll_path)

        # 2. 程序所在目录
        dll_name = "wyhkm.dll"
        if getattr(sys, 'frozen', False):
            base = os.path.dirname(sys.executable)
            local_dll = os.path.join(base, dll_name)
            if os.path.isfile(local_dll):
                search_paths.append(local_dll)
            # PyInstaller onedir 模式: datas 文件在 _internal 目录
            meipass = getattr(sys, '_MEIPASS', '')
            if meipass:
                meipass_dll = os.path.join(meipass, dll_name)
                if os.path.isfile(meipass_dll):
                    search_paths.append(meipass_dll)
        else:
            base = os.path.dirname(
                os.path.dirname(os.path.abspath(__file__))
            )
            local_dll = os.path.join(base, dll_name)
            if os.path.isfile(local_dll):
                search_paths.append(local_dll)

        # 3. 系统 PATH
        search_paths.append(dll_name)

        for path in search_paths:
            try:
                self._dll = ctypes.CDLL(path)
                logger.debug("HID: 已加载 {}", path)
                return True
            except OSError:
                continue

        logger.info(
            "HID: 未找到 wyhkm.dll，无涯盒子不可用。"
            "请将 wyhkm.dll 放到程序目录（{}）", base
        )
        return False

    # ── 连接管理 ──────────────────────────────────────

    def _try_connect(self):
        """搜索并打开设备"""
        if not self._dll:
            return

        with self._lock:
            # 已连接 → 验证
            if self._dev_handle:
                try:
                    if self._dll.HKMIsOpen(ctypes.c_void_p(self._dev_handle), 0):
                        self._available = True
                        return
                except Exception:
                    pass
                self._close_locked()

            # 搜索设备
            try:
                dev_id = self._dll.HKMSearchDevice(
                    ctypes.c_uint32(self._vid),
                    ctypes.c_uint32(self._pid),
                    ctypes.c_uint32(0),  # 所有模式
                )
            except Exception as e:
                logger.debug("HID: HKMSearchDevice 调用失败: {}", e)
                self._available = False
                return

            if dev_id == 0xFFFFFFFF:
                self._available = False
                return

            # 打开设备（DPI 模式 0 = 每显示器 DPI 感知）
            try:
                handle = self._dll.HKMOpen(
                    ctypes.c_uint32(dev_id),
                    ctypes.c_uint32(0),
                )
            except Exception as e:
                logger.debug("HID: HKMOpen 调用失败: {}", e)
                self._available = False
                return

            if not handle:
                self._available = False
                return

            self._dev_handle = handle
            self._available = True
            self._device_info = (
                f"无涯盒子 VID=0x{self._vid:04X} PID=0x{self._pid:04X}"
            )

            # 设置鼠标坐标随机偏移（模拟真人）
            if self._mouse_offset > 0:
                self._dll.HKMSetMousePosMaxOffset(
                    ctypes.c_void_p(handle),
                    ctypes.c_uint32(self._mouse_offset),
                )

            # 设置字符串编码模式
            self._dll.HKMSetMode(
                ctypes.c_void_p(handle),
                ctypes.c_uint32(4),  # 属性4=字符串编码
                ctypes.c_uint32(self._string_mode),
            )

            logger.info("HID: {} 已连接", self._device_info)

    def _close_locked(self):
        """关闭设备（锁内调用）"""
        if self._dev_handle:
            try:
                self._dll.HKMReleaseKeyboard(ctypes.c_void_p(self._dev_handle))
            except Exception:
                pass
            try:
                self._dll.HKMReleaseMouse(ctypes.c_void_p(self._dev_handle))
            except Exception:
                pass
            try:
                self._dll.HKMClose(ctypes.c_void_p(self._dev_handle))
            except Exception:
                pass
        self._dev_handle = None
        self._available = False
        self._device_info = ""

    @property
    def available(self) -> bool:
        """设备是否可用"""
        if not self._dll:
            return False
        if self._dev_handle:
            return True
        # 定时重检
        if self._auto_detect:
            self._try_connect()
        return self._available

    @property
    def device_info(self) -> str:
        return self._device_info

    def _h(self) -> ctypes.c_void_p:
        """获取设备句柄（ctypes 类型）"""
        if not self._dev_handle:
            raise ConnectionError("无涯盒子未连接")
        return ctypes.c_void_p(self._dev_handle)

    def _scan_loop(self):
        """后台检测线程 - 仅在设备不可用时尝试重连"""
        while True:
            time.sleep(self._scan_interval)
            if not self._available:
                self._try_connect()

    # ── 鼠标操作 ──────────────────────────────────────

    def move_to(self, x: int, y: int):
        """移动鼠标到指定屏幕坐标"""
        with self._lock:
            self._dll.HKMMoveTo(
                self._h(), ctypes.c_int32(x), ctypes.c_int32(y)
            )

    def click(self, x: int, y: int, button: int = 1):
        """
        鼠标点击

        Args:
            x, y: 屏幕坐标
            button: 1=左键 2=右键 3=中键
        """
        with self._lock:
            self._dll.HKMMoveTo(
                self._h(), ctypes.c_int32(x), ctypes.c_int32(y)
            )
            if button == 1:
                self._dll.HKMLeftClick(self._h())
            elif button == 2:
                self._dll.HKMRightClick(self._h())
            elif button == 3:
                self._dll.HKMMiddleClick(self._h())

    def double_click(self, x: int, y: int):
        """双击"""
        with self._lock:
            self._dll.HKMMoveTo(
                self._h(), ctypes.c_int32(x), ctypes.c_int32(y)
            )
            self._dll.HKMLeftDoubleClick(self._h())

    def scroll(self, x: int, y: int, lines: int = 3):
        """
        鼠标滚轮

        Args:
            x, y: 鼠标位置
            lines: 滚动行数，正=向上，负=向下
        """
        with self._lock:
            self._dll.HKMMoveTo(
                self._h(), ctypes.c_int32(x), ctypes.c_int32(y)
            )
            self._dll.HKMMouseWheel(self._h(), ctypes.c_int32(lines))

    # ── 键盘操作 ──────────────────────────────────────

    def key_press(self, key):
        """
        按键（按下+弹起）

        Args:
            key: 键名字符串（如 "Enter"、"Ctrl+C"）或虚拟键码整数
        """
        with self._lock:
            if isinstance(key, str):
                self._dll.HKMKeyPress(self._h(), ctypes.c_wchar_p(key))
            else:
                self._dll.HKMKeyPress(self._h(), ctypes.c_uint32(key))

    def key_down(self, key):
        """按键按下"""
        with self._lock:
            if isinstance(key, str):
                self._dll.HKMKeyDown(self._h(), ctypes.c_wchar_p(key))
            else:
                self._dll.HKMKeyDown(self._h(), ctypes.c_uint32(key))

    def key_up(self, key):
        """按键弹起"""
        with self._lock:
            if isinstance(key, str):
                self._dll.HKMKeyUp(self._h(), ctypes.c_wchar_p(key))
            else:
                self._dll.HKMKeyUp(self._h(), ctypes.c_uint32(key))

    def hotkey(self, combo: str):
        """
        组合键

        Args:
            combo: 组合键字符串，用 "+" 连接，如 "Ctrl+C"、"Ctrl+V"、"Alt+Tab"
        """
        with self._lock:
            self._dll.HKMKeyPress(self._h(), ctypes.c_wchar_p(combo))

    def random_delay(self, min_ms: int = 50, max_ms: int = 100):
        """随机延时（毫秒），由 DLL 内部实现"""
        with self._lock:
            self._dll.HKMDelayRnd(
                self._h(), ctypes.c_uint32(min_ms), ctypes.c_uint32(max_ms)
            )

    def release_all_keys(self):
        """释放所有按下的键"""
        with self._lock:
            self._dll.HKMReleaseKeyboard(self._h())

    def release_mouse(self):
        """释放所有鼠标按键"""
        with self._lock:
            self._dll.HKMReleaseMouse(self._h())

    # ── 文本输入 ──────────────────────────────────────

    def type_text(self, text: str):
        """
        输入文本（支持中文）

        通过 HKMOutputString 直接输出，DLL 内部处理编码和输入法。
        如果某些输入法下中文乱码，会降级到剪贴板 + Ctrl+V 方式。
        """
        with self._lock:
            result = self._dll.HKMOutputString(
                self._h(), ctypes.c_wchar_p(text)
            )
        if not result:
            logger.info("HID: HKMOutputString 失败，降级到剪贴板")
            self._paste_text(text)
        else:
            logger.debug("HID: HKMOutputString 成功")

    def _paste_text(self, text: str):
        """通过剪贴板 + Ctrl+V 粘贴文本（降级方案）"""
        logger.info("HID: 开始剪贴板粘贴流程")
        self._set_clipboard(text)
        time.sleep(0.2)
        with self._lock:
            self._dll.HKMKeyPress(self._h(), ctypes.c_wchar_p("Ctrl+V"))
        logger.info("HID: Ctrl+V 已发送")

    def _set_clipboard(self, text: str):
        """设置系统剪贴板（使用 pyperclip 或 Win32 API）"""
        try:
            # 优先使用 pyperclip（更可靠）
            import pyperclip
            pyperclip.copy(text)
            return
        except ImportError:
            pass
        
        # 回退到 Win32 API
        try:
            CF_UNICODETEXT = 13
            GMEM_MOVEABLE = 0x0002
            
            kernel32 = ctypes.windll.kernel32
            user32 = ctypes.windll.user32
            
            # 设置正确的返回类型
            kernel32.GlobalAlloc.restype = ctypes.c_void_p
            kernel32.GlobalLock.restype = ctypes.c_void_p
            user32.SetClipboardData.restype = ctypes.c_void_p
            
            if not user32.OpenClipboard(None):
                logger.debug("HID: OpenClipboard 失败")
                return
            
            user32.EmptyClipboard()
            
            # 编码为 UTF-16LE + null terminator
            data = text.encode('utf-16-le') + b'\x00\x00'
            
            h = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
            if not h:
                logger.debug("HID: GlobalAlloc 失败")
                user32.CloseClipboard()
                return
            
            p = kernel32.GlobalLock(h)
            if not p:
                logger.debug("HID: GlobalLock 失败")
                kernel32.GlobalFree(h)
                user32.CloseClipboard()
                return
            
            ctypes.memmove(p, data, len(data))
            kernel32.GlobalUnlock(h)
            
            user32.SetClipboardData(CF_UNICODETEXT, h)
            user32.CloseClipboard()
        except Exception as e:
            logger.error("HID: 设置剪贴板失败: {}", e)

    def press_enter(self):
        """按回车键"""
        self.key_press("Enter")

    def press_escape(self):
        """按 ESC 键"""
        self.key_press("Esc")

    def press_tab(self):
        """按 Tab 键"""
        self.key_press("Tab")

    # ── 高级操作 ──────────────────────────────────────

    def click_and_type(self, x: int, y: int, text: str, clear_first: bool = True):
        """
        点击输入框并输入文本

        Args:
            x, y: 输入框坐标
            text: 要输入的文本
            clear_first: 是否先 Ctrl+A 全选清除
        """
        self.click(x, y)
        time.sleep(0.15)
        if clear_first:
            self.hotkey("Ctrl+A")
            time.sleep(0.05)
            self.key_press("Delete")
            time.sleep(0.05)
        self.type_text(text)

    # ── 生命周期 ──────────────────────────────────────

    def close(self):
        """关闭设备连接，释放资源"""
        with self._lock:
            self._close_locked()
        logger.info("HID: 无涯盒子已关闭")

    def __del__(self):
        # 解释器关闭时不要尝试获取锁——锁可能已被销毁，会导致进程级别的悬挂或异常
        try:
            handle = self._dev_handle
            dll = self._dll
            self._dev_handle = None
            self._available = False
            if handle and dll:
                try:
                    dll.HKMClose(ctypes.c_void_p(handle))
                except Exception:
                    pass
        except Exception:
            pass

    def __repr__(self):
        status = "已连接" if self._available else "未连接"
        return f"WuyaHidDevice({status}, {self._device_info})"


# ── 全局单例 ────────────────────────────────────────
_hid_instance: Optional[WuyaHidDevice] = None


def get_hid_device(config: dict = None) -> Optional[WuyaHidDevice]:
    """
    获取全局 HID 设备实例

    如果设备未插入，返回 None，调用方应降级到软件操作（wxauto）

    Args:
        config: HID 配置段（来自 settings.yaml 的 hid_input 部分）
    """
    global _hid_instance

    if _hid_instance is not None:
        if _hid_instance.available:
            return _hid_instance
        _hid_instance.close()
        _hid_instance = None

    cfg = config or {}
    try:
        device = WuyaHidDevice(
            vid=cfg.get("vid", 0),
            pid=cfg.get("pid", 0),
            dll_path=cfg.get("dll_path", ""),
            scan_interval=cfg.get("scan_interval", 30),
            auto_detect=cfg.get("auto_detect", True),
            mouse_offset=cfg.get("mouse_offset", 3),
            string_mode=cfg.get("string_mode", 1),
        )
        if device.available:
            _hid_instance = device
            return device
        return None
    except Exception as e:
        logger.debug("HID: 初始化失败: {}", e)
        return None
