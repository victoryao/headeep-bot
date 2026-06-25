"""最简单有效的方式：激活窗口 → 点输入框(y=0.85) → 粘贴 → 发送"""
import pyautogui
import pyperclip
import time
import ctypes
from ctypes import wintypes

pyautogui.FAILSAFE = False
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

hwnd = user32.FindWindowW(None, "微信")
rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
wx_w = rect.right - rect.left
wx_h = rect.bottom - rect.top
print(f"微信: {wx_w}x{wx_h}")

# 激活窗口
fg = user32.GetForegroundWindow()
fg_thread = user32.GetWindowThreadProcessId(fg, None)
tg_thread = user32.GetWindowThreadProcessId(hwnd, None)
cur_thread = kernel32.GetCurrentThreadId()
if fg_thread != tg_thread:
    user32.AttachThreadInput(cur_thread, fg_thread, True)
    user32.AttachThreadInput(cur_thread, tg_thread, True)
user32.SetForegroundWindow(hwnd)
if fg_thread != tg_thread:
    user32.AttachThreadInput(cur_thread, fg_thread, False)
    user32.AttachThreadInput(cur_thread, tg_thread, False)
time.sleep(1)

# 截图
pyautogui.screenshot(r'debug_shots\simple_before.png')

# 点输入框 y=0.85（已验证有效）
input_x = rect.left + int(wx_w * 0.65)
input_y = rect.top + int(wx_h * 0.85)
print(f"点输入框: ({input_x}, {input_y})")
pyautogui.click(input_x, input_y)
time.sleep(0.4)

# 粘贴
pyperclip.copy("你好")
time.sleep(0.2)
pyautogui.hotkey('ctrl', 'v')
time.sleep(0.3)

# 发送
pyautogui.press('enter')
time.sleep(0.5)

pyautogui.screenshot(r'debug_shots\simple_after.png')
print("完成！看截图 simple_after.png")
