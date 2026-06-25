"""截图测试 - 查看微信窗口和点击位置"""
import pyautogui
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

# 截图看看当前状态
screenshot1 = pyautogui.screenshot()
screenshot1.save('wechat_before.png')
print("截图已保存: wechat_before.png")

# 计算输入框位置 (更靠下的位置)
input_x = wx_left + int(wx_width * 0.65)
input_y = wx_top + int(wx_height * 0.82)  # 更靠下
print(f"点击输入框: ({input_x}, {input_y})")

# 点击
pyautogui.click(input_x, input_y)
time.sleep(0.5)

# 再截图看看点击后
screenshot2 = pyautogui.screenshot()
screenshot2.save('wechat_after.png')
print("截图已保存: wechat_after.png")

# 输入文字
import pyperclip
test_text = "测试"
pyperclip.copy(test_text)
pyautogui.hotkey('ctrl', 'v')
time.sleep(0.3)

# 截图看看输入后
screenshot3 = pyautogui.screenshot()
screenshot3.save('wechat_typed.png')
print("截图已保存: wechat_typed.png")
