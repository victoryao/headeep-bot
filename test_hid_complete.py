"""HID 完整测试 - 点击+粘贴+发送"""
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

if not hid.available:
    print("HID 设备未连接")
    exit(1)

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# 找微信窗口
hwnd = user32.FindWindowW(None, "微信")
if not hwnd:
    print("未找到微信窗口")
    exit(1)

rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
wx_w = rect.right - rect.left
wx_h = rect.bottom - rect.top
print(f"微信窗口: ({rect.left}, {rect.top}) {wx_w}x{wx_h}")

# 强制激活窗口
foreground_hwnd = user32.GetForegroundWindow()
foreground_thread = user32.GetWindowThreadProcessId(foreground_hwnd, None)
target_thread = user32.GetWindowThreadProcessId(hwnd, None)
current_thread = kernel32.GetCurrentThreadId()

if foreground_thread != target_thread:
    user32.AttachThreadInput(current_thread, foreground_thread, True)
    user32.AttachThreadInput(current_thread, target_thread, True)

user32.SetForegroundWindow(hwnd)

if foreground_thread != target_thread:
    user32.AttachThreadInput(current_thread, foreground_thread, False)
    user32.AttachThreadInput(current_thread, target_thread, False)

time.sleep(1)
print(f"前台窗口匹配: {user32.GetForegroundWindow() == hwnd}")

# 用 HID 点击输入框（多个位置）
positions = [
    (0.65, 0.68, "位置1"),
    (0.65, 0.70, "位置2"),
    (0.65, 0.72, "位置3"),
]

for i, (rx, ry, desc) in enumerate(positions):
    click_x = rect.left + int(wx_w * rx)
    click_y = rect.top + int(wx_h * ry)
    print(f"\n{desc}: ({click_x}, {click_y})")
    
    # HID 点击
    hid.click(click_x, click_y)
    time.sleep(0.5)
    
    # 设置剪贴板
    test_text = f"HID测试{i+1}"
    pyperclip.copy(test_text)
    time.sleep(0.3)
    
    # 验证剪贴板
    check = pyperclip.paste()
    print(f"  剪贴板: '{check}', 匹配: {check == test_text}")
    
    # HID Ctrl+V
    hid.hotkey('Ctrl+V')
    time.sleep(0.3)
    
    # HID Enter
    hid.key_press('Enter')
    time.sleep(0.5)

print("\n完成！")
