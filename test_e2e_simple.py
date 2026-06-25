"""端到端测试：检测姚强新消息 → 自动回复"""
import pyautogui
import pyperclip
import time
import ctypes
from ctypes import wintypes
import sys
sys.path.insert(0, 'core')

pyautogui.FAILSAFE = False
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

def activate_wechat(hwnd):
    """AttachThreadInput 激活"""
    fg = user32.GetForegroundWindow()
    fg_thread = user32.GetWindowThreadProcessId(fg, None)
    tg_thread = user32.GetWindowThreadProcessId(hwnd, None)
    cur_thread = kernel32.GetCurrentThreadId()
    if fg_thread != tg_thread:
        user32.AttachThreadInput(cur_thread, fg_thread, True)
        user32.AttachThreadInput(cur_thread, tg_thread, True)
    user32.SetForegroundWindow(hwnd)
    if fg_thread != tg_thread:
        user32.AttachThreadInput(cur_thread, fg_thread, False)
        user32.AttachThreadInput(cur_thread, tg_thread, False)
    time.sleep(1)

def send_text(text, hwnd):
    """发送文字到当前聊天"""
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    wx_w = rect.right - rect.left
    wx_h = rect.bottom - rect.top
    
    # 点输入框 y=0.85
    input_x = rect.left + int(wx_w * 0.65)
    input_y = rect.top + int(wx_h * 0.85)
    print(f"  点输入框 ({input_x}, {input_y})")
    pyautogui.click(input_x, input_y)
    time.sleep(0.4)
    
    # 粘贴
    pyperclip.copy(text)
    time.sleep(0.2)
    pyautogui.hotkey('ctrl', 'v')
    time.sleep(0.3)
    
    # 发送
    pyautogui.press('enter')
    time.sleep(0.5)
    print(f"  发送完成: {text[:50]}")

# ========== 主流程 ==========

# 1. 找微信窗口
hwnd = user32.FindWindowW(None, "微信")
if not hwnd:
    print("未找到微信窗口")
    exit(1)

rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
wx_w = rect.right - rect.left
wx_h = rect.bottom - rect.top
print(f"微信窗口: ({rect.left}, {rect.top}) {wx_w}x{wx_h}")

# 2. 截图-初始状态
pyautogui.screenshot(r'debug_shots\e2e_0_start.png')
print("初始截图: e2e_0_start.png")

# 3. 激活窗口
activate_wechat(hwnd)
print(f"激活: {user32.GetForegroundWindow() == hwnd}")

# 4. 用 OCR 看侧边栏（简单方法：先截图侧边栏区域）
from PIL import Image
sidebar_region = (
    rect.left + int(wx_w * 0.02),
    rect.top + int(wx_h * 0.10),
    int(wx_w * 0.26),
    int(wx_h * 0.88)
)
sidebar_img = pyautogui.screenshot(region=sidebar_region)
sidebar_img.save(r'debug_shots\e2e_sidebar.png')
print("侧边栏截图: e2e_sidebar.png")

# 5. 尝试发送"你好"到当前聊天
print("\n=== 发送测试 ===")
send_text("端到端测试你好", hwnd)

# 6. 截图-最终
pyautogui.screenshot(r'debug_shots\e2e_final.png')
print("最终截图: e2e_final.png")
print("\n完成！")
