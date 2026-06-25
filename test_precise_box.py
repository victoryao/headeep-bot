"""精准定位输入框 - 只点右侧聊天区域的底部"""
import pyautogui
import pyperclip
import time
import ctypes
from ctypes import wintypes

pyautogui.FAILSAFE = False
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

hwnd = user32.FindWindowW(None, "微信")
if not hwnd:
    print("未找到微信窗口")
    exit(1)

rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
wx_w = rect.right - rect.left
wx_h = rect.bottom - rect.top
print(f"微信窗口: ({rect.left}, {rect.top}) {wx_w}x{wx_h}")

# 强制激活
foreground_hwnd = user32.GetForegroundWindow()
foreground_thread = user32.GetWindowThreadProcessId(foreground_hwnd, None)
target_thread = user32.GetWindowThreadProcessId(hwnd, None)
current_thread = kernel32.GetCurrentThreadId()

if foreground_thread != target_thread:
    user32.AttachThreadInput(current_thread, foreground_thread, True)
    user32.AttachThreadInput(current_thread, target_thread, True)

user32.SetForegroundWindow(hwnd)
if foreground_thread != target_thread:
    user32.AttachThreadInput(current_thread, foreground_thread, False)
    user32.AttachThreadInput(current_thread, target_thread, False)

time.sleep(1)
print(f"前台: {user32.GetForegroundWindow() == hwnd}")

# 关键：侧边栏占左边~28%，输入框在右侧聊天区底部
# 尝试只点右侧底部区域
positions = [
    (0.55, 0.76, "右侧中"),
    (0.65, 0.76, "右侧右"),
    (0.60, 0.78, "偏右下"),
    (0.55, 0.74, "偏右上"),
]

for rx, ry, desc in positions:
    click_x = rect.left + int(wx_w * rx)
    click_y = rect.top + int(wx_h * ry)
    print(f"\n{desc}: ({click_x}, {click_y}) [{rx:.0%}, {ry:.0%}]")
    
    pyautogui.click(click_x, click_y)
    time.sleep(0.4)
    
    pyperclip.copy(f"坐标{int(rx*100)}_{int(ry*100)}")
    time.sleep(0.2)
    
    pyautogui.hotkey('ctrl', 'v')
    time.sleep(0.3)
    
    pyautogui.press('enter')
    time.sleep(0.3)

print("\n完成！检查当前聊天窗口")
