"""简单测试 - 发送'你好'"""
import pyautogui
import pyperclip
import time
import ctypes
from ctypes import wintypes

pyautogui.FAILSAFE = False

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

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

# 验证激活
new_fg = user32.GetForegroundWindow()
print(f"前台窗口匹配: {new_fg == hwnd}")

# 点击输入框 (窗口右下角区域)
wx_w = rect.right - rect.left
wx_h = rect.bottom - rect.top
click_x = rect.left + int(wx_w * 0.65)
click_y = rect.top + int(wx_h * 0.78)
print(f"点击: ({click_x}, {click_y})")

pyautogui.click(click_x, click_y)
time.sleep(0.5)

# 输入"你好"
pyperclip.copy("你好")
time.sleep(0.2)
pyautogui.hotkey('ctrl', 'v')
time.sleep(0.5)

# 发送
pyautogui.press('enter')
time.sleep(0.5)

print("完成！")
