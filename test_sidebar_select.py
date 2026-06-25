"""先选中联系人，再发消息"""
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
print(f"微信: ({rect.left}, {rect.top}) {wx_w}x{wx_h}")

# 激活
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

# 步骤1: 点击侧边栏选中"姚强" (约第3-4个联系人，y≈0.20-0.25)
# 先截图看看
pyautogui.screenshot(r'debug_shots\step0_start.png')

# 点击侧边栏联系人列表区域 (x=0.25-0.30, y=0.20-0.30)
sidebar_x = rect.left + int(wx_w * 0.28)
contact_y = rect.top + int(wx_h * 0.22)
print(f"\n步骤1: 点击侧边栏 ({sidebar_x}, {contact_y}) 选中联系人")
pyautogui.click(sidebar_x, contact_y)
time.sleep(0.8)

pyautogui.screenshot(r'debug_shots\step1_contact_selected.png')

# 步骤2: 输入并发送
pyperclip.copy("侧边栏法你好")
time.sleep(0.3)
pyautogui.hotkey('ctrl', 'v')
time.sleep(0.4)
pyautogui.press('enter')

time.sleep(0.5)
pyautogui.screenshot(r'debug_shots\step2_sent.png')
print("完成！")
