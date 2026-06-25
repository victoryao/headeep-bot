"""键盘导航测试 - 不用鼠标点击"""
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
print(f"前台窗口匹配: {user32.GetForegroundWindow() == hwnd}")

# 方法：用键盘导航到输入框
# 1. 先按 Escape 确保没有弹出窗口
print("按 Escape...")
pyautogui.press('escape')
time.sleep(0.3)

# 2. 按 Tab 多次尝试聚焦输入框
print("按 Tab 键...")
for i in range(3):
    pyautogui.press('tab')
    time.sleep(0.2)

# 3. 输入文字
print("输入文字...")
pyperclip.copy("键盘测试你好")
time.sleep(0.2)
pyautogui.hotkey('ctrl', 'v')
time.sleep(0.5)

# 4. 发送
print("按 Enter...")
pyautogui.press('enter')
time.sleep(0.5)

print("完成！")
