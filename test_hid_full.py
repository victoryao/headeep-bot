"""HID 完整流程测试 - 点击+粘贴+发送"""
import sys
sys.path.insert(0, 'core')

from hid_input import WuyaHidDevice
import pyperclip
import time
import ctypes
from ctypes import wintypes

# 连接 HID
hid = WuyaHidDevice(vid=0x2612, pid=0x1701)
print(f"HID 可用: {hid.available}")

if not hid.available:
    print("HID 设备未连接")
    exit(1)

# 找微信窗口
user32 = ctypes.windll.user32
hwnd = user32.FindWindowW(None, "微信")
rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
wx_left, wx_top = rect.left, rect.top
wx_width = rect.right - rect.left
wx_height = rect.bottom - rect.top
print(f"微信窗口: ({wx_left}, {wx_top}) {wx_width}x{wx_height}")

# 激活窗口
user32.SetForegroundWindow(hwnd)
time.sleep(1)

# 用 HID 点击输入框（多个位置尝试）
positions = [
    (0.60, 0.75, "位置1"),
    (0.65, 0.75, "位置2"),
    (0.70, 0.75, "位置3"),
    (0.65, 0.70, "位置4"),
    (0.65, 0.80, "位置5"),
]

for i, (rx, ry, desc) in enumerate(positions):
    input_x = wx_left + int(wx_width * rx)
    input_y = wx_top + int(wx_height * ry)
    print(f"\n尝试 {desc}: ({input_x}, {input_y})")
    
    # HID 点击
    try:
        hid.click(input_x, input_y)
        print(f"  HID 点击成功")
    except Exception as e:
        print(f"  HID 点击失败: {e}")
        continue
    
    time.sleep(0.5)
    
    # 用 pyperclip 设置剪贴板
    test_text = f"HID测试{i+1}"
    pyperclip.copy(test_text)
    time.sleep(0.2)
    
    # 用 HID 发送 Ctrl+V
    try:
        hid.hotkey('Ctrl+V')
        print(f"  HID Ctrl+V 成功")
    except Exception as e:
        print(f"  HID Ctrl+V 失败: {e}")
    
    time.sleep(0.3)
    
    # 用 HID 发送 Enter
    try:
        hid.key_press('Enter')
        print(f"  HID Enter 成功")
    except Exception as e:
        print(f"  HID Enter 失败: {e}")
    
    time.sleep(0.5)

print("\n完成！")
