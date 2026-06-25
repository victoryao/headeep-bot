"""精确坐标测试 - 多次尝试不同位置"""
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

# 尝试多个位置
positions = [
    (0.65, 0.70, "位置1: 65%x70%"),
    (0.65, 0.75, "位置2: 65%x75%"),
    (0.50, 0.72, "位置3: 50%x72%"),
    (0.70, 0.72, "位置4: 70%x72%"),
]

for i, (rx, ry, desc) in enumerate(positions):
    input_x = wx_left + int(wx_width * rx)
    input_y = wx_top + int(wx_height * ry)
    print(f"尝试 {desc} -> ({input_x}, {input_y})")
    
    pyautogui.click(input_x, input_y)
    time.sleep(0.3)
    
    test_text = f"测试{i+1}"
    pyperclip.copy(test_text)
    pyautogui.hotkey('ctrl', 'v')
    time.sleep(0.3)
    
    pyautogui.press('enter')
    time.sleep(0.5)

print("完成！")
