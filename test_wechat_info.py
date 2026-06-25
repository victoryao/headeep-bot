"""检查微信窗口详细信息"""
import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32

# 找微信窗口
hwnd = user32.FindWindowW(None, "微信")
if not hwnd:
    print("未找到微信窗口")
    exit(1)

# 获取窗口类名
class_name = ctypes.create_unicode_buffer(256)
user32.GetClassNameW(hwnd, class_name, 256)
print(f"窗口类名: {class_name.value}")

# 获取窗口样式
style = user32.GetWindowLongW(hwnd, -16)  # GWL_STYLE
ex_style = user32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
print(f"窗口样式: 0x{style:08X}")
print(f"扩展样式: 0x{ex_style:08X}")

# 检查是否是顶层窗口
print(f"顶层窗口: {user32.GetTopWindow(0) == hwnd}")

# 获取前台窗口
foreground = user32.GetForegroundWindow()
print(f"前台窗口句柄: {foreground}")
print(f"微信是前台: {foreground == hwnd}")

# 枚举所有微信相关的窗口
print("\n所有窗口:")
def enum_cb(h, _):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(h, buf, 256)
    cls = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(h, cls, 256)
    if buf.value or cls.value:
        print(f"  hwnd={h}, title='{buf.value}', class='{cls.value}'")
    return True

user32.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(enum_cb), 0)
