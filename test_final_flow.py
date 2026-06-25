"""完整流程：选中姚强 → 发你好"""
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

# 截图-初始
pyautogui.screenshot(r'debug_shots\final_0_start.png')

# 步骤1: 点击侧边栏选"姚强" (第4个联系人)
yaoqiang_x = rect.left + int(wx_w * 0.28)
yaoqiang_y = rect.top + int(wx_h * 0.26)
print(f"步骤1: 点侧边栏选姚强 ({yaoqiang_x}, {yaoqiang_y})")
pyautogui.click(yaoqiang_x, yaoqiang_y)
time.sleep(0.8)

pyautogui.screenshot(r'debug_shots\final_1_yaoqiang_selected.png')

# 步骤2: 发"你好"
pyperclip.copy("你好")
time.sleep(0.3)
pyautogui.hotkey('ctrl', 'v')
time.sleep(0.4)
pyautogui.press('enter')
time.sleep(0.5)

pyautogui.screenshot(r'debug_shots\final_2_sent.png')
print("完成！")
