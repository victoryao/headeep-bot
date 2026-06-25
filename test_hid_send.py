"""快速测试 HID 发送消息"""
import sys
sys.path.insert(0, 'core')

from hid_input import WuyaHidDevice
import time

# 1. 连接 HID (指定 VID/PID)
hid = WuyaHidDevice(vid=0x2612, pid=0x1701)
print(f"HID 可用: {hid.available}")
print(f"设备信息: {hid.device_info}")

if not hid.available:
    print("HID 设备未连接，退出")
    sys.exit(1)

# 2. 找微信窗口
import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32
hwnd = user32.FindWindowW(None, "微信")
if not hwnd:
    print("未找到微信窗口")
    sys.exit(1)

# 获取窗口位置
rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
wx_left, wx_top = rect.left, rect.top
wx_width = rect.right - rect.left
wx_height = rect.bottom - rect.top
print(f"微信窗口: ({wx_left}, {wx_top}) {wx_width}x{wx_height}")

# 3. 激活微信窗口
user32.SetForegroundWindow(hwnd)
time.sleep(1)

# 4. 点击输入框区域（右下方）
input_x = wx_left + int(wx_width * 0.65)
input_y = wx_top + int(wx_height * 0.75)
print(f"点击输入框: ({input_x}, {input_y})")
hid.click(input_x, input_y)
time.sleep(1)

# 5. 输入文字
test_text = "测试消息"
print(f"输入文字: {test_text}")
hid.type_text(test_text)
time.sleep(1)

# 6. 按 Enter 发送
print("按 Enter 发送...")
hid.key_press('Enter')
time.sleep(0.5)

print("完成！")
