"""Test: find input box using OCR of send button as reference"""
import sys
sys.path.insert(0, '.')
from core.wechat_vision import WeChatVision
import pyautogui
import time

wx = WeChatVision()
wx.connect()
wx._activate_window()
time.sleep(0.5)

left, top, w, h = wx._get_window_rect()
print(f'Window: left={left} top={top} w={w} h={h}')

# Click 姚强
wx._click(left + 200, top + 155)
time.sleep(2)

# Screenshot bottom portion of chat area (bottom 40%)
chat_left = left + w // 3
bottom_top = top + int(h * 0.6)
chat_w = w - w // 3
bottom_h = h - int(h * 0.6)
img = pyautogui.screenshot(region=(chat_left, bottom_top, chat_w, bottom_h))
img.save('debug_shots/bottom_chat.png')

# OCR the bottom portion
from rapidocr_onnxruntime import RapidOCR
ocr = RapidOCR()
result, _ = ocr(img)
print(f'\nBottom chat OCR ({len(result or [])} items):')
send_btn = None
emoji_btn = None
if result:
    for r in result:
        box = r[0]
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        text = r[1]
        conf = r[2]
        avg_y = sum(ys) / len(ys)
        # Convert back to window-relative coordinates
        win_y = avg_y + h * 0.6
        win_x = sum(xs) / len(xs) + w // 3
        print(f'  "{text}" ({conf:.2f}) @ win_x={win_x:.0f} win_y={win_y:.0f}')
        
        if '发送' in text or 'Send' in text.lower():
            send_btn = (win_x, win_y, min(xs) + w//3, min(ys) + h*0.6, max(xs) + w//3, max(ys) + h*0.6)
        elif '😀' in text or '😄' in text or '表情' in text:
            emoji_btn = (win_x, win_y)

# Calculate input box position from send button
if send_btn:
    sx, sy, s_left, s_top, s_right, s_bottom = send_btn
    # Input box is to the left of send button, slightly above its center
    inp_x = left + int((s_left + s_right) / 2) - 200  # ~200px left of send center
    inp_y = top + int((s_top + s_bottom) / 2) - 20    # ~20px above send center
    print(f'\nSend button found: center=({sx:.0f}, {sy:.0f}), bounds=({s_left:.0f},{s_top:.0f})-({s_right:.0f},{s_bottom:.0f})')
    print(f'Calculated input pos: ({inp_x}, {inp_y})')
    print(f'Relative to window: ({inp_x-left}, {inp_y-top})')
    print(f'As ratio: x={((inp_x-left)/w):.3f} y={((inp_y-top)/h):.3f}')
else:
    print('\nSend button NOT found')

# Compare with current fixed ratio
inp_x_old, inp_y_old = wx._chat_input_pos()
print(f'\nCurrent fixed pos: ({inp_x_old}, {inp_y_old})')
print(f'Relative to window: ({inp_x_old-left}, {inp_y_old-top})')
print(f'As ratio: x={((inp_x_old-left)/w):.3f} y={((inp_y_old-top)/h):.3f}')
