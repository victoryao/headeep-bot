"""自诊断测试 - 截图验证每一步"""
import pyautogui
import pyperclip
import time
import ctypes
from ctypes import wintypes
import os

pyautogui.FAILSAFE = False
SCREENSHOT_DIR = r"c:\project\headeep-bot\headeep-bot\debug_shots"
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

def screenshot(name):
    path = os.path.join(SCREENSHOT_DIR, name)
    pyautogui.screenshot(path)
    print(f"截图: {path}")
    return path

# 1. 初始截图
screenshot("00_before.png")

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

# 检查当前前台窗口
current_fg = user32.GetForegroundWindow()
print(f"当前前台: {current_fg}, 微信: {hwnd}")

# 2. 强制激活
foreground_hwnd = user32.GetForegroundWindow()
foreground_thread = user32.GetWindowThreadProcessId(foreground_hwnd, None)
target_thread = user32.GetWindowThreadProcessId(hwnd, None)
current_thread = kernel32.GetCurrentThreadId()

if foreground_thread != target_thread:
    user32.AttachThreadInput(current_thread, foreground_thread, True)
    user32.AttachThreadInput(current_thread, target_thread, True)

user32.SetForegroundWindow(hwnd)
user32.ShowWindow(hwnd, 9)  # SW_RESTORE + show

if foreground_thread != target_thread:
    user32.AttachThreadInput(current_thread, foreground_thread, False)
    user32.AttachThreadInput(current_thread, target_thread, False)

time.sleep(1)

# 3. 激活后截图
fg = user32.GetForegroundWindow()
print(f"激活后前台: {fg}, 匹配微信: {fg == hwnd}")

# 获取最新位置
user32.GetWindowRect(hwnd, ctypes.byref(rect))
wx_w = rect.right - rect.left
wx_h = rect.bottom - rect.top

screenshot("01_activated.png")

# 4. 测试多个点击位置
test_positions = [
    (0.5, 0.68, "02_click_50_68.png"),
    (0.5, 0.72, "03_click_50_72.png"),
    (0.65, 0.65, "04_click_65_65.png"),
    (0.65, 0.70, "05_click_65_70.png"),
    (0.30, 0.70, "06_click_30_70.png"),
]

for rx, ry, shot_name in test_positions:
    click_x = rect.left + int(wx_w * rx)
    click_y = rect.top + int(wx_h * ry)
    print(f"\n>>> 点击 ({click_x}, {click_y}) 相对({rx}, {ry})")
    
    # 点击前截图
    screenshot(f"pre_{shot_name}")
    
    # 点击
    pyautogui.click(click_x, click_y)
    time.sleep(0.3)
    
    # 点击后截图 - 看输入框是否有光标
    screenshot(shot_name)
    
    # 设剪贴板
    test_text = f"测试{int(rx*100)}_{int(ry*100)}"
    pyperclip.copy(test_text)
    time.sleep(0.2)
    
    # Ctrl+V
    pyautogui.hotkey('ctrl', 'v')
    time.sleep(0.3)
    
    # 截图看是否有文字
    screenshot(f"pasted_{shot_name}")
    
    # Enter
    pyautogui.press('enter')
    time.sleep(0.3)

screenshot("zz_after_all.png")
print("\n完成！截图在 debug_shots 目录")
