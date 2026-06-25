"""测试 HID Ctrl+V 是否工作"""
import sys
sys.path.insert(0, 'core')

from hid_input import WuyaHidDevice
import pyperclip
import time
import ctypes
from ctypes import wintypes

# 连接 HID
hid = WuyaHidDevice(vid=0x2612, pid=0x1701)
print(f"HID 可用: {hid.available}")

# 找记事本窗口（或创建一个新的）
user32 = ctypes.windll.user32

# 打开记事本
import subprocess
proc = subprocess.Popen(['notepad.exe'])
time.sleep(2)

# 找记事本窗口 - 尝试多种标题
hwnd = None
for title in ["无标题 - 记事本", "Untitled - Notepad", "记事本"]:
    hwnd = user32.FindWindowW(None, title)
    if hwnd:
        break

if not hwnd:
    # 枚举所有窗口找记事本
    found_hwnd = [None]
    def enum_cb(h, _):
        buf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(h, buf, 256)
        if '记事本' in buf.value or 'Notepad' in buf.value:
            found_hwnd[0] = h
            return False
        return True
    user32.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(enum_cb), 0)
    hwnd = found_hwnd[0]

if not hwnd:
    print("未找到记事本窗口")
    exit(1)

print(f"找到记事本窗口: {hwnd}")

user32.SetForegroundWindow(hwnd)
time.sleep(1)

# 用 pyperclip 设置剪贴板
test_text = "HID Ctrl+V 测试"
pyperclip.copy(test_text)
print(f"剪贴板内容: {pyperclip.paste()}")

# 用 HID 发送 Ctrl+V
print("发送 HID Ctrl+V...")
try:
    hid.hotkey('Ctrl+V')
    print("HID Ctrl+V 成功")
except Exception as e:
    print(f"HID Ctrl+V 失败: {e}")

time.sleep(1)

# 用 pyautogui 发送 Ctrl+V 对比
print("发送 pyautogui Ctrl+V...")
import pyautogui
pyautogui.hotkey('ctrl', 'v')
print("pyautogui Ctrl+V 成功")

time.sleep(2)
print("完成！请查看记事本内容")
