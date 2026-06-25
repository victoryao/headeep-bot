"""测试 HID 鼠标点击是否工作"""
import sys
sys.path.insert(0, 'core')

from hid_input import WuyaHidDevice
import time
import ctypes
from ctypes import wintypes

# 连接 HID
hid = WuyaHidDevice(vid=0x2612, pid=0x1701)
print(f"HID 可用: {hid.available}")
print(f"设备信息: {hid.device_info}")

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

# 测试 HID 点击 - 点击输入框区域（从截图看大约在窗口底部 1/4 处）
# 输入框大约在 y=0.78 位置
test_x = wx_left + int(wx_width * 0.65)
test_y = wx_top + int(wx_height * 0.78)
print(f"测试 HID 点击: ({test_x}, {test_y})")

try:
    hid.click(test_x, test_y)
    print("HID 点击成功")
except Exception as e:
    print(f"HID 点击失败: {e}")

time.sleep(1)

# 测试 HID 键盘输入
print("测试 HID 输入文字...")
try:
    hid.type_text("HID测试")
    print("HID type_text 成功")
except Exception as e:
    print(f"HID type_text 失败: {e}")

time.sleep(0.5)

# 测试 HID Enter
print("测试 HID Enter...")
try:
    hid.key_press('Enter')
    print("HID Enter 成功")
except Exception as e:
    print(f"HID Enter 失败: {e}")

print("\n完成！")
