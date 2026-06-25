"""用 UI Automation 找微信输入框"""
import time
import ctypes
from ctypes import wintypes

# 尝试用 UI Automation
try:
    import comtypes
    comtypes.CoInitialize()
    from comtypes import client
    
    # 获取 UI Automation 接口
    ui_automation = client.CreateObject("UIAutomationClient.CUIAutomation")
    
    # 找微信窗口
    hwnd = ctypes.windll.user32.FindWindowW(None, "微信")
    if not hwnd:
        print("未找到微信窗口")
        exit(1)
    
    print(f"微信窗口句柄: {hwnd}")
    
    # 从窗口根元素开始查找
    root = ui_automation.ElementFromHandle(hwnd)
    print(f"根元素: {root.CurrentName}")
    
    # 查找输入框 (Edit 控件)
    def find_edit_control(element, depth=0):
        if depth > 10:
            return None
        
        # 检查当前元素是否是编辑框
        control_type = element.CurrentControlType
        # ControlType_Edit = 50004
        if control_type == 50004:
            name = element.CurrentName
            print(f"找到编辑框: '{name}' at depth {depth}")
            return element
        
        # 遍历子元素
        walker = ui_automation.CreateTreeWalker(
            ui_automation.CreatePropertyCondition(
                30005,  # TreeScope_Children
                None
            )
        )
        
        # 简单遍历
        try:
            children = element.GetChildren()
            for child in children:
                result = find_edit_control(child, depth + 1)
                if result:
                    return result
        except:
            pass
        
        return None
    
    # 尝试直接查找
    print("查找输入框...")
    edit = find_edit_control(root)
    
    if edit:
        # 获取输入框位置
        rect = edit.CurrentBoundingRectangle
        print(f"输入框位置: left={rect.left}, top={rect.top}, width={rect.right-rect.left}, height={rect.bottom-rect.top}")
        
        # 点击输入框中心
        center_x = (rect.left + rect.right) // 2
        center_y = (rect.top + rect.bottom) // 2
        print(f"输入框中心: ({center_x}, {center_y})")
        
        import pyautogui
        import pyperclip
        
        pyautogui.click(center_x, center_y)
        time.sleep(0.5)
        
        test_text = "UI Automation 测试"
        pyperclip.copy(test_text)
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(0.5)
        
        pyautogui.press('enter')
        print("消息已发送！")
    else:
        print("未找到输入框")
        
except Exception as e:
    print(f"UI Automation 失败: {e}")
    import traceback
    traceback.print_exc()
