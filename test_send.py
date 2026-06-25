"""独立测试：验证发送消息全链路"""
import sys
sys.path.insert(0, '.')
import time
import pyautogui

from core.wechat_vision import WeChatVision
from safety.text_splitter import TextSplitter

print("=" * 60)
print("测试：微信消息发送全链路")
print("=" * 60)

# 1. 初始化
wx = WeChatVision()
wx.connect()

left, top, w, h = wx._get_window_rect()
print(f"\n[1] 窗口信息: left={left} top={top} w={w} h={h}")

# 如果窗口太小，先激活主窗口再重新连接
if w < 600 or h < 400:
    print(f"    窗口太小 ({w}x{h})，可能是弹窗，重新激活查找...")
    import ctypes
    ctypes.windll.user32.ShowWindow(wx._window._hWnd, 9)  # SW_RESTORE
    wx._activate_window()
    time.sleep(1)
    wx.connect()  # 重新连接
    left, top, w, h = wx._get_window_rect()
    print(f"    重新连接后: left={left} top={top} w={w} h={h}")

wx._activate_window()
time.sleep(0.5)

# 2. 打开姚强会话
print("\n[2] 打开姚强会话...")
ok = wx.open_session('姚强')
print(f"    open_session 结果: {ok}")
time.sleep(2)

# 3. 截图整个窗口，看OCR能找到什么
print("\n[3] 全窗口OCR扫描...")
img = pyautogui.screenshot(region=(left, top, w, h))
img.save('debug_shots/test_send_full.png')

result, _ = wx._ocr(img)
print(f"    OCR 共找到 {len(result or [])} 个文本块")

# 找"发送"按钮
send_found = False
if result:
    for r in result:
        text = r[1].strip()
        box = r[0]
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        avg_y = sum(ys) / len(ys)
        
        # 打印底部30%区域的所有文本
        if avg_y > h * 0.7:
            print(f"    底部: \"{text}\" @ x={min(xs):.0f}-{max(xs):.0f} y={min(ys):.0f}-{max(ys):.0f}")
        
        if '发送' in text:
            send_found = True
            btn_left, btn_right = min(xs), max(xs)
            btn_top, btn_bottom = min(ys), max(ys)
            btn_h = btn_bottom - btn_top
            print(f"\n    >>> 找到发送按钮! bounds=({btn_left:.0f},{btn_top:.0f})-({btn_right:.0f},{btn_bottom:.0f}) h={btn_h}")
            
            # 计算输入框位置
            inp_y = top + int((btn_top + btn_bottom) / 2 - btn_h * 1.5)
            sidebar_right = btn_left * 0.38
            inp_x = left + int((sidebar_right + btn_left) / 2)
            print(f"    >>> 计算输入框: ({inp_x}, {inp_y})")

if not send_found:
    print("\n    !!! 未找到'发送'按钮！列出所有OCR结果:")
    if result:
        for r in result:
            text = r[1].strip()
            box = r[0]
            xs = [p[0] for p in box]
            ys = [p[1] for p in box]
            print(f"    \"{text}\" @ x={min(xs):.0f}-{max(xs):.0f} y={min(ys):.0f}-{max(ys):.0f}")

# 4. 测试 _chat_input_pos
print("\n[4] 测试 _chat_input_pos...")
inp_x, inp_y = wx._chat_input_pos()
print(f"    返回: ({inp_x}, {inp_y})")
print(f"    相对窗口: ({inp_x - left}, {inp_y - top})")
print(f"    比例: x={((inp_x - left) / w):.3f} y={((inp_y - top) / h):.3f}")

# 5. 实际发送测试消息
print("\n[5] 发送测试消息...")
test_msg = "测试消息 - 请忽略"
success = wx.send_message(test_msg)
print(f"    send_message 返回: {success}")

# 6. 截图看结果
time.sleep(1)
img_after = pyautogui.screenshot(region=(left, top, w, h))
img_after.save('debug_shots/test_send_after.png')
print(f"\n[6] 发送后截图已保存: debug_shots/test_send_after.png")

print("\n" + "=" * 60)
print("测试完成")
print("=" * 60)
