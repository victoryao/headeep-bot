"""用 SendInput API 直接发送键盘输入"""
import pyperclip
import time
import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# SendInput structures
class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]

class INPUT(ctypes.Structure):
    class _INPUT(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT)]
    _anonymous_ = ("_input",)
    _fields_ = [
        ("type", wintypes.DWORD),
        ("_input", _INPUT),
    ]

def send_key_si(vk_code, key_up=False):
    """用 SendInput 发送按键"""
    inp = INPUT()
    inp.type = 1  # INPUT_KEYBOARD
    inp.ki.wVk = vk_code
    inp.ki.wScan = user32.MapVirtualKeyW(vk_code, 0)
    inp.ki.dwFlags = 0x0002 if key_up else 0  # KEYEVENTF_KEYUP
    inp.ki.time = 0
    inp.ki.dwExtraInfo = ctypes.pointer(ctypes.c_ulong(0))
    
    result = user32.SendInput(1, ctypes.pointer(inp), ctypes.sizeof(INPUT))
    return result

def send_key_combo(vk1, vk2):
    """发送组合键"""
    send_key_si(vk1)      # key1 down
    time.sleep(0.02)
    send_key_si(vk2)      # key2 down
    time.sleep(0.02)
    send_key_si(vk2, True)  # key2 up
    time.sleep(0.02)
    send_key_si(vk1, True)  # key1 up

# 找微信窗口
hwnd = user32.FindWindowW(None, "微信")
if not hwnd:
    print("未找到微信窗口")
    exit(1)

rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
print(f"微信窗口: ({rect.left}, {rect.top}) {rect.right-rect.left}x{rect.bottom-rect.top}")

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
print(f"前台窗口: {user32.GetForegroundWindow() == hwnd}")

# 方法1: 先点击输入框
import pyautogui
wx_w = rect.right - rect.left
wx_h = rect.bottom - rect.top
click_x = rect.left + int(wx_w * 0.65)
click_y = rect.top + int(wx_h * 0.70)
print(f"点击: ({click_x}, {click_y})")

pyautogui.click(click_x, click_y)
time.sleep(0.5)

# 方法2: 用 SendInput 发送 Ctrl+V
print("剪贴板准备...")
pyperclip.copy("SendInput你好")
time.sleep(0.3)
print(f"剪贴板: '{pyperclip.paste()}'")

print("发送 Ctrl+V (SendInput)...")
VK_CONTROL = 0x11
VK_V = 0x56
send_key_combo(VK_CONTROL, VK_V)
time.sleep(0.5)

# 发送 Enter
print("发送 Enter...")
VK_RETURN = 0x0D
send_key_si(VK_RETURN)
time.sleep(0.05)
send_key_si(VK_RETURN, True)
time.sleep(0.5)

print("完成！")
