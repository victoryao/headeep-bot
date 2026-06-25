"""用 win32gui 找微信输入框"""
import time
import ctypes
from ctypes import wintypes

try:
    import win32gui
    import win32con
    
    # 找微信窗口
    hwnd = win32gui.FindWindow(None, "微信")
    if not hwnd:
        print("未找到微信窗口")
        exit(1)
    
    print(f"微信窗口句柄: {hwnd}")
    
    # 获取窗口位置
    rect = win32gui.GetWindowRect(hwnd)
    print(f"窗口位置: {rect}")
    
    # 枚举子窗口
    def enum_child_windows(hwnd, lParam):
        children.append(hwnd)
        return True
    
    children = []
    win32gui.EnumChildWindows(hwnd, enum_child_windows, 0)
    
    print(f"\n找到 {len(children)} 个子窗口:")
    for i, child_hwnd in enumerate(children):
        class_name = win32gui.GetClassName(child_hwnd)
        window_text = win32gui.GetWindowText(child_hwnd)
        child_rect = win32gui.GetWindowRect(child_hwnd)
        print(f"  [{i}] hwnd={child_hwnd}, class='{class_name}', text='{window_text[:50]}', rect={child_rect}")
    
    # 查找编辑框
    print("\n查找编辑框控件...")
    edit_hwnd = win32gui.FindWindowEx(hwnd, 0, "Edit", None)
    if edit_hwnd:
        edit_rect = win32gui.GetWindowRect(edit_hwnd)
        print(f"找到编辑框: hwnd={edit_hwnd}, rect={edit_rect}")
        
        # 点击编辑框中心
        center_x = (edit_rect[0] + edit_rect[2]) // 2
        center_y = (edit_rect[1] + edit_rect[3]) // 2
        print(f"编辑框中心: ({center_x}, {center_y})")
        
        import pyautogui
        import pyperclip
        
        pyautogui.click(center_x, center_y)
        time.sleep(0.5)
        
        test_text = "win32gui 测试"
        pyperclip.copy(test_text)
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(0.5)
        
        pyautogui.press('enter')
        print("消息已发送！")
    else:
        print("未找到 Edit 控件")
        
except ImportError:
    print("win32gui 未安装，尝试其他方法...")
except Exception as e:
    print(f"错误: {e}")
    import traceback
    traceback.print_exc()
