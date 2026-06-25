"""测试剪贴板功能"""
import pyperclip
import time

# 测试剪贴板
test_text = "剪贴板测试123"
pyperclip.copy(test_text)
time.sleep(0.2)

# 读取剪贴板内容验证
clipboard_content = pyperclip.paste()
print(f"写入: {test_text}")
print(f"读取: {clipboard_content}")
print(f"匹配: {test_text == clipboard_content}")
