"""强制激活微信窗口并发送消息"""
import pyautogui
import pyperclip
import time
import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# 找微信窗口
hwnd = user32.FindWindowW(None, "微信")
if not hwnd:
    print("未找到微信窗口")
    exit(1)

rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
print(f"微信窗口: ({rect.left}, {rect.top}) {rect.right-rect.left}x{rect.bottom-rect.top}")

# 强制激活窗口
def force_activate_window(hwnd):
    """强制激活窗口"""
    # 获取当前前台窗口的线程 ID
    foreground_hwnd = user32.GetForegroundWindow()
    foreground_thread = user32.GetWindowThreadProcessId(foreground_hwnd, None)
    
    # 获取目标窗口的线程 ID
    target_thread = user32.GetWindowThreadProcessId(hwnd, None)
    
    # 获取当前线程 ID
    current_thread = kernel32.GetCurrentThreadId()
    
    # AttachThreadInput - 将当前线程附加到前台窗口的线程
    if foreground_thread != target_thread:
        user32.AttachThreadInput(current_thread, foreground_thread, True)
        user32.AttachThreadInput(current_thread, target_thread, True)
    
    # 设置前台窗口
    user32.SetForegroundWindow(hwnd)
    
    # 分离线程
    if foreground_thread != target_thread:
        user32.AttachThreadInput(current_thread, foreground_thread, False)
        user32.AttachThreadInput(current_thread, target_thread, False)
    
    # 验证
    time.sleep(0.3)
    new_foreground = user32.GetForegroundWindow()
    print(f"激活后前台窗口: {new_foreground}, 匹配: {new_foreground == hwnd}")
    return new_foreground == hwnd

print("\n尝试激活微信窗口...")
activated = force_activate_window(hwnd)

if not activated:
    print("窗口激活失败，尝试最小化再恢复...")
    user32.ShowWindow(hwnd, 6)  # SW_MINIMIZE
    time.sleep(0.5)
    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    time.sleep(0.5)
    force_activate_window(hwnd)

time.sleep(0.5)

# 点击输入框
wx_width = rect.right - rect.left
wx_height = rect.bottom - rect.top
input_x = rect.left + int(wx_width * 0.65)
input_y = rect.top + int(wx_height * 0.75)
print(f"\n点击输入框: ({input_x}, {input_y})")

pyautogui.click(input_x, input_y)
time.sleep(0.5)

# 输入文字
test_text = "强制激活测试"
pyperclip.copy(test_text)
pyautogui.hotkey('ctrl', 'v')
time.sleep(0.5)

# 发送 Enter
pyautogui.press('enter')
time.sleep(0.5)

print("完成！")
