"""测试键盘快捷键聚焦输入框"""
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

# 激活微信窗口
user32.SetForegroundWindow(hwnd)
time.sleep(1)

# 方法1: 用 Ctrl+F 打开搜索，然后 Esc 关闭，看是否能聚焦输入框
print("方法1: Ctrl+F 然后 Esc...")
pyautogui.hotkey('ctrl', 'f')
time.sleep(0.5)
pyautogui.press('escape')
time.sleep(0.5)

# 输入文字
test_text = "快捷键测试1"
pyperclip.copy(test_text)
pyautogui.hotkey('ctrl', 'v')
time.sleep(0.3)
pyautogui.press('enter')
time.sleep(0.5)

# 方法2: 直接用 Tab 键
print("方法2: Tab 键...")
pyautogui.press('tab')
time.sleep(0.3)

test_text = "快捷键测试2"
pyperclip.copy(test_text)
pyautogui.hotkey('ctrl', 'v')
time.sleep(0.3)
pyautogui.press('enter')
time.sleep(0.5)

print("完成！")
