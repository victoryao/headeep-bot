"""安全测试 - 只点击+粘贴，不用Escape/Tab"""
import pyautogui
import pyperclip
import time
import ctypes
from ctypes import wintypes

pyautogui.FAILSAFE = False

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# 找微信窗口
hwnd = user32.FindWindowW(None, "微信")
if not hwnd:
    print("未找到微信窗口")
    exit(1)

rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
wx_w = rect.right - rect.left
wx_h = rect.bottom - rect.top
print(f"微信窗口: ({rect.left}, {rect.top}) {wx_w}x{wx_h}")

# 强制激活窗口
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
print(f"前台窗口匹配: {user32.GetForegroundWindow() == hwnd}")

# 先清空剪贴板
pyperclip.copy("")
time.sleep(0.2)

# 点击输入框 - 尝试不同位置
# 输入框应该在聊天区域底部，工具栏上方
# 从截图分析，输入框大约在窗口高度的 68-72% 位置
positions = [
    (0.65, 0.70, "位置1: 65%x70%"),
]

for rx, ry, desc in positions:
    click_x = rect.left + int(wx_w * rx)
    click_y = rect.top + int(wx_h * ry)
    print(f"\n{desc} -> ({click_x}, {click_y})")
    
    # 点击
    pyautogui.click(click_x, click_y)
    time.sleep(0.5)
    
    # 设置剪贴板并验证
    test_text = "安全测试你好"
    pyperclip.copy(test_text)
    time.sleep(0.3)
    
    # 验证剪贴板
    clipboard_check = pyperclip.paste()
    print(f"剪贴板内容: '{clipboard_check}', 匹配: {clipboard_check == test_text}")
    
    # 粘贴
    pyautogui.hotkey('ctrl', 'v')
    time.sleep(0.5)
    
    # 发送
    pyautogui.press('enter')
    time.sleep(0.5)

print("\n完成！")
