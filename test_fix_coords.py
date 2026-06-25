"""修正坐标测试"""
import pyautogui
import pyperclip
import time
import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32
hwnd = user32.FindWindowW(None, "微信")
rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
wx_left, wx_top = rect.left, rect.top
wx_width = rect.right - rect.left
wx_height = rect.bottom - rect.top
print(f"微信窗口: ({wx_left}, {wx_top}) {wx_width}x{wx_height}")

user32.SetForegroundWindow(hwnd)
time.sleep(1)

# 输入框应该在聊天区域下方，工具栏上方
# 从截图看，输入框大约在 y=820-870 范围
input_x = wx_left + int(wx_width * 0.65)
input_y = wx_top + int(wx_height * 0.72)  # 72% 高度，在工具栏上方
print(f"点击输入框: ({input_x}, {input_y})")

pyautogui.click(input_x, input_y)
time.sleep(0.5)

test_text = "坐标修正测试"
pyperclip.copy(test_text)
pyautogui.hotkey('ctrl', 'v')
time.sleep(0.5)

pyautogui.press('enter')
time.sleep(0.5)

print("完成！")
