"""现在测试：搜索姚强 → 发中文消息"""
# -*- coding: utf-8 -*-
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pyautogui
import pyperclip
import time
import ctypes
from ctypes import wintypes

pyautogui.FAILSAFE = False
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# ── 1. 找微信窗口 ──
hwnd = user32.FindWindowW(None, "微信")
if not hwnd:
    print("[!] 未找到微信窗口")
    exit(1)

rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
wx_w = rect.right - rect.left
wx_h = rect.bottom - rect.top
print(f"[OK] 微信窗口: ({rect.left}, {rect.top}) {wx_w}x{wx_h}")

# ── 2. AttachThreadInput 激活 ──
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
print(f"[OK] 激活成功: {user32.GetForegroundWindow() == hwnd}")

# ── 3. 截图初始 ──
pyautogui.screenshot(r'debug_shots\now_0_start.png')
print("[1] 初始截图: now_0_start.png")

# ── 4. 点搜索框 ──
search_x = rect.left + int(wx_w * 0.14)
search_y = rect.top + int(wx_h * 0.06)
print(f"[2] 点搜索框 ({search_x}, {search_y})")
pyautogui.click(search_x, search_y)
time.sleep(1)

pyautogui.screenshot(r'debug_shots\now_1_box_clicked.png')

# ── 5. 输入"姚强" ──
print("[3] 输入 姚强")
pyperclip.copy("姚强")
time.sleep(0.3)
pyautogui.hotkey('ctrl', 'a')  # 全选清空旧文字
time.sleep(0.2)
pyautogui.hotkey('ctrl', 'v')  # 粘贴
time.sleep(2)

pyautogui.screenshot(r'debug_shots\now_2_typed.png')

# ── 6. 点搜索结果 ──
result_x = rect.left + int(wx_w * 0.14)
result_y = rect.top + int(wx_h * 0.18)
print(f"[4] 点搜索结果 ({result_x}, {result_y})")
pyautogui.click(result_x, result_y)
time.sleep(1.5)

pyautogui.screenshot(r'debug_shots\now_3_result_clicked.png')

# ── 7. 发中文消息 ──
reply = "测试中文你好吗"
print(f"[5] 发送: {reply}")
pyperclip.copy(reply)
time.sleep(0.3)
pyautogui.hotkey('ctrl', 'v')
time.sleep(0.4)
pyautogui.press('enter')
time.sleep(0.5)

pyautogui.screenshot(r'debug_shots\now_4_sent.png')
print("[DONE] 全部完成！")
