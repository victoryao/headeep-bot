"""测试用 pyautogui 发送消息（排除 HID 问题）"""
import pyautogui
import pyperclip
import time
import ctypes
from ctypes import wintypes

# 找微信窗口
user32 = ctypes.windll.user32
hwnd = user32.FindWindowW(None, "微信")
if not hwnd:
    print("未找到微信窗口")
    exit(1)

# 获取窗口位置
rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
wx_left, wx_top = rect.left, rect.top
wx_width = rect.right - rect.left
wx_height = rect.bottom - rect.top
print(f"微信窗口: ({wx_left}, {wx_top}) {wx_width}x{wx_height}")

# 激活微信
user32.SetForegroundWindow(hwnd)
time.sleep(1)

# 点击输入框
input_x = wx_left + int(wx_width * 0.65)
input_y = wx_top + int(wx_height * 0.75)
print(f"点击输入框: ({input_x}, {input_y})")
pyautogui.click(input_x, input_y)
time.sleep(0.5)

# 输入文字
test_text = "pyautogui测试消息"
print(f"输入: {test_text}")
pyperclip.copy(test_text)
time.sleep(0.3)
pyautogui.hotkey('ctrl', 'v')
time.sleep(0.5)

# 按 Enter
print("按 Enter...")
pyautogui.press('enter')
time.sleep(0.5)

print("完成！")
