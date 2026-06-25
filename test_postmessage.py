"""用 PostMessage 直接发送消息到微信窗口"""
import time
import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32

# 找微信窗口
hwnd = user32.FindWindowW(None, "微信")
if not hwnd:
    print("未找到微信窗口")
    exit(1)

rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
print(f"微信窗口: ({rect.left}, {rect.top}) {rect.right-rect.left}x{rect.bottom-rect.top}")

# 激活窗口
user32.SetForegroundWindow(hwnd)
time.sleep(1)

# 检查窗口是否在前台
foreground = user32.GetForegroundWindow()
print(f"前台窗口: {foreground}, 微信窗口: {hwnd}, 匹配: {foreground == hwnd}")

# 方法1: 用 PostMessage 发送 WM_KEYDOWN/WM_KEYUP
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_CHAR = 0x0102

# 发送 'A' 键 (虚拟键码 0x41)
print("\n方法1: PostMessage 发送 'A' 键...")
user32.PostMessageW(hwnd, WM_KEYDOWN, 0x41, 0)
time.sleep(0.1)
user32.PostMessageW(hwnd, WM_KEYUP, 0x41, 0xC0000000)
time.sleep(0.5)

# 方法2: 用 SendMessage 发送 WM_CHAR
print("方法2: SendMessage 发送字符...")
# 发送中文字符需要通过剪贴板
import pyperclip
pyperclip.copy("PostMessage测试")
time.sleep(0.3)

# 发送 Ctrl+V
VK_CONTROL = 0x11
VK_V = 0x56

user32.PostMessageW(hwnd, WM_KEYDOWN, VK_CONTROL, 0)
time.sleep(0.05)
user32.PostMessageW(hwnd, WM_KEYDOWN, VK_V, 0)
time.sleep(0.05)
user32.PostMessageW(hwnd, WM_KEYUP, VK_V, 0xC0000000)
time.sleep(0.05)
user32.PostMessageW(hwnd, WM_KEYUP, VK_CONTROL, 0xC0000000)
time.sleep(0.5)

# 发送 Enter
VK_RETURN = 0x0D
user32.PostMessageW(hwnd, WM_KEYDOWN, VK_RETURN, 0)
time.sleep(0.05)
user32.PostMessageW(hwnd, WM_KEYUP, VK_RETURN, 0xC0000000)

print("\n完成！")
