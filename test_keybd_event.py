"""用 keybd_event 直接发送键盘输入"""
import pyperclip
import time
import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

def send_key(vk_code, scan_code=None):
    """发送按键"""
    if scan_code is None:
        scan_code = user32.MapVirtualKeyW(vk_code, 0)
    user32.keybd_event(vk_code, scan_code, 0, 0)
    time.sleep(0.05)
    user32.keybd_event(vk_code, scan_code, 0x0002, 0)  # KEYEVENTF_KEYUP

def send_hotkey(vk1, vk2):
    """发送组合键"""
    scan1 = user32.MapVirtualKeyW(vk1, 0)
    scan2 = user32.MapVirtualKeyW(vk2, 0)
    user32.keybd_event(vk1, scan1, 0, 0)
    time.sleep(0.05)
    user32.keybd_event(vk2, scan2, 0, 0)
    time.sleep(0.05)
    user32.keybd_event(vk2, scan2, 0x0002, 0)
    time.sleep(0.05)
    user32.keybd_event(vk1, scan1, 0x0002, 0)

# 找微信窗口
hwnd = user32.FindWindowW(None, "微信")
if not hwnd:
    print("未找到微信窗口")
    exit(1)

rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
print(f"微信窗口: ({rect.left}, {rect.top}) {rect.right-rect.left}x{rect.bottom-rect.top}")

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

# 按 Escape
print("按 Escape...")
send_key(0x1B)  # VK_ESCAPE
time.sleep(0.3)

# 按 Tab 3次
print("按 Tab...")
for i in range(3):
    send_key(0x09)  # VK_TAB
    time.sleep(0.2)

# 输入文字 (剪贴板 + Ctrl+V)
print("输入文字...")
pyperclip.copy("keybd_event测试")
time.sleep(0.3)

# 发送 Ctrl+V
print("发送 Ctrl+V...")
send_hotkey(0x11, 0x56)  # VK_CONTROL, VK_V
time.sleep(0.5)

# 发送 Enter
print("发送 Enter...")
send_key(0x0D)  # VK_RETURN
time.sleep(0.5)

print("完成！")
