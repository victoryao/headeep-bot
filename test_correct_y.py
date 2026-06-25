"""用正确的 y 坐标 0.82-0.88 测试输入框"""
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

# 激活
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

# 先截图
pyautogui.screenshot(r'debug_shots\before_correct_y.png')

# 方法A: 点击右侧聊天区底部(y=0.85)
# 方法B: 点击当前联系人侧边栏(x=0.30, y=自动) 来自动聚焦输入框
positions = [
    # (x_ratio, y_ratio, "描述")
    (0.65, 0.85, "y=0.85 x=0.65"),
    (0.60, 0.85, "y=0.85 x=0.60"),
    (0.55, 0.88, "y=0.88 x=0.55"),
    (0.30, 0.15, "侧边栏-当前联系人"),
]

for rx, ry, desc in positions:
    click_x = rect.left + int(wx_w * rx)
    click_y = rect.top + int(wx_h * ry)
    print(f"\n{desc}: ({click_x}, {click_y})")
    
    pyautogui.click(click_x, click_y)
    time.sleep(0.5)
    
    pyperclip.copy(desc)
    time.sleep(0.2)
    print(f"  剪贴板: '{pyperclip.paste()}'")
    
    pyautogui.hotkey('ctrl', 'v')
    time.sleep(0.4)
    
    pyautogui.press('enter')
    time.sleep(0.4)

# 截图验证
pyautogui.screenshot(r'debug_shots\after_correct_y.png')
print("\n完成！查看 debug_shots 截图")
