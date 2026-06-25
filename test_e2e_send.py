"""完整端到端发送测试：打开会话→验证→发送"""
import sys
sys.path.insert(0, '.')
import time
import pyautogui
from core.wechat_vision import WeChatVision

print("=" * 60)
print("端到端测试：打开姚强会话→验证→发送消息")
print("=" * 60)

wx = WeChatVision()
wx.connect()
l, t, w, h = wx._get_window_rect()
print(f"\n[1] 窗口: {l},{t},{w},{h}")

# 激活窗口
wx._activate_window()
time.sleep(0.5)

# 打开会话
print("\n[2] 打开姚强会话...")
ok = wx.open_session('姚强')
print(f"    结果: {ok}")
time.sleep(1.5)

# 截图验证聊天是否打开
img1 = pyautogui.screenshot(region=(l, t, w, h))
img1.save('debug_shots/e2e_step2_after_open.png')
print(f"    截图保存: debug_shots/e2e_step2_after_open.png")

# OCR检查
result1, _ = wx._ocr(img1)
has_send = any('发送' in r[1] for r in (result1 or []))
print(f"    找到发送按钮: {has_send}")

if not has_send:
    print("\n    !!! 聊天没打开，尝试直接点击侧栏中的姚强...")
    # 直接点击侧栏中的姚强
    for r in (result1 or []):
        if '姚强' in r[1].strip() and '@' not in r[1]:
            box = r[0]
            ys = [p[1] for p in box]
            # 只取侧栏中的（x < w*0.35）
            xs = [p[0] for p in box]
            if max(xs) < w * 0.35:
                cx = l + (min(xs) + max(xs)) // 2
                cy = t + (min(ys) + max(ys)) // 2
                print(f"    点击侧栏姚强: ({cx}, {cy})")
                pyautogui.click(cx, cy)
                time.sleep(1.5)
                break
    
    # 再次截图验证
    img2 = pyautogui.screenshot(region=(l, t, w, h))
    img2.save('debug_shots/e2e_step2b_sidebar_click.png')
    result2, _ = wx._ocr(img2)
    has_send = any('发送' in r[1] for r in (result2 or []))
    print(f"    再次检查发送按钮: {has_send}")

if has_send:
    print("\n[3] 聊天已打开，准备发送消息...")
    
    # 使用 _chat_input_pos 定位输入框
    inp_x, inp_y = wx._chat_input_pos()
    print(f"    输入框位置: ({inp_x}, {inp_y})")
    
    # 点击输入框
    pyautogui.click(inp_x, inp_y)
    time.sleep(0.3)
    
    # 用剪贴板粘贴文本
    import pyperclip
    pyperclip.copy("测试消息请忽略")
    time.sleep(0.1)
    pyautogui.hotkey('ctrl', 'v')
    time.sleep(0.3)
    
    # 截图验证文本是否出现
    img3 = pyautogui.screenshot(region=(l, t, w, h))
    img3.save('debug_shots/e2e_step3_typed.png')
    print(f"    输入后截图: debug_shots/e2e_step3_typed.png")
    
    # 按Enter发送
    print("\n[4] 按Enter发送...")
    pyautogui.press('enter')
    time.sleep(1)
    
    # 最终截图
    img4 = pyautogui.screenshot(region=(l, t, w, h))
    img4.save('debug_shots/e2e_step4_sent.png')
    print(f"    发送后截图: debug_shots/e2e_step4_sent.png")
    
    # 验证消息是否出现在聊天中
    result4, _ = wx._ocr(img4)
    sent = any('测试消息' in r[1] or '忽略' in r[1] for r in (result4 or []))
    print(f"    消息已发送: {sent}")
else:
    print("\n    聊天无法打开，请检查截图")

print("\n" + "=" * 60)
print("测试完成")
