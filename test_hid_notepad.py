"""HID 在记事本中测试完整流程"""
import sys
sys.path.insert(0, 'core')

from hid_input import WuyaHidDevice
import pyperclip
import time
import ctypes
from ctypes import wintypes
import subprocess

# 连接 HID
hid = WuyaHidDevice(vid=0x2612, pid=0x1701)
print(f"HID 可用: {hid.available}")

# 打开记事本
proc = subprocess.Popen(['notepad.exe'])
time.sleep(2)

# 找记事本窗口
user32 = ctypes.windll.user32
hwnd = None
for title in ["无标题 - 记事本", "Untitled - Notepad", "记事本"]:
    hwnd = user32.FindWindowW(None, title)
    if hwnd:
        break

if not hwnd:
    # 枚举窗口
    found = [None]
    def enum_cb(h, _):
        buf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(h, buf, 256)
        if '记事本' in buf.value or 'Notepad' in buf.value:
            found[0] = h
            return False
        return True
    user32.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(enum_cb), 0)
    hwnd = found[0]

if not hwnd:
    print("未找到记事本")
    exit(1)

print(f"记事本窗口: {hwnd}")
user32.SetForegroundWindow(hwnd)
time.sleep(1)

# HID 点击记事本编辑区域
rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
cx = (rect.left + rect.right) // 2
cy = (rect.top + rect.bottom) // 2
print(f"点击记事本中心: ({cx}, {cy})")

hid.click(cx, cy)
time.sleep(0.5)

# 用 HID 发送文字
test_text = "HID记事本测试123"
print(f"输入文字: {test_text}")

# 方法1: 直接用 type_text
try:
    hid.type_text(test_text)
    print("type_text 完成")
except Exception as e:
    print(f"type_text 失败: {e}")

time.sleep(0.5)

# 方法2: 剪贴板 + Ctrl+V
print("\n测试剪贴板+Ctrl+V...")
pyperclip.copy("剪贴板测试456")
time.sleep(0.2)

try:
    hid.hotkey('Ctrl+V')
    print("Ctrl+V 完成")
except Exception as e:
    print(f"Ctrl+V 失败: {e}")

time.sleep(0.5)

# 用 HID 发送 Enter
print("\n发送 Enter...")
try:
    hid.key_press('Enter')
    print("Enter 完成")
except Exception as e:
    print(f"Enter 失败: {e}")

time.sleep(1)
print("\n完成！请查看记事本")
