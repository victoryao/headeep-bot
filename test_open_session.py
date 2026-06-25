"""测试 open_session 搜索流程：搜姚强 → 发你好"""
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

# 截图-开始
pyautogui.screenshot(r'debug_shots\search_0_start.png')

# 步骤1: 点搜索框 (0.14, 0.06)
search_x = rect.left + int(wx_w * 0.14)
search_y = rect.top + int(wx_h * 0.06)
print(f"\n步骤1: 点搜索框 ({search_x}, {search_y})")
pyautogui.click(search_x, search_y)
time.sleep(1)

pyautogui.screenshot(r'debug_shots\search_1_box_clicked.png')

# 步骤2: 输入"姚强"
print("步骤2: 输入姚强")
pyperclip.copy("姚强")
time.sleep(0.3)
pyautogui.hotkey('ctrl', 'a')  # 先全选（如果搜索框有旧文字）
time.sleep(0.2)
pyautogui.hotkey('ctrl', 'v')
time.sleep(2)  # 等搜索结果出来

pyautogui.screenshot(r'debug_shots\search_2_typed.png')

# 步骤3: 点搜索结果 (0.14, 0.18)
result_x = rect.left + int(wx_w * 0.14)
result_y = rect.top + int(wx_h * 0.18)
print(f"步骤3: 点搜索结果 ({result_x}, {result_y})")
pyautogui.click(result_x, result_y)
time.sleep(1.5)

pyautogui.screenshot(r'debug_shots\search_3_result_clicked.png')

# 步骤4: 发消息
print("步骤4: 发送你好")
pyperclip.copy("搜索法你好")
time.sleep(0.3)
pyautogui.hotkey('ctrl', 'v')
time.sleep(0.3)
pyautogui.press('enter')
time.sleep(0.5)

pyautogui.screenshot(r'debug_shots\search_4_sent.png')
print("完成！")
