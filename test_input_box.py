"""Test: find input box position dynamically"""
import sys
sys.path.insert(0, '.')
from core.wechat_vision import WeChatVision
import pyautogui
import time

wx = WeChatVision()
wx.connect()
left, top, w, h = wx._get_window_rect()
print(f'Window: left={left} top={top} w={w} h={h}')

# Open chat
wx.open_session('姚强')
time.sleep(2)

# Screenshot the chat area (right 2/3 of window)
chat_left = left + w // 3
chat_top = top
chat_w = w - w // 3
chat_h = h
img = pyautogui.screenshot(region=(chat_left, chat_top, chat_w, chat_h))
img.save('debug_shots/chat_area.png')

# OCR the chat area
from rapidocr_onnxruntime import RapidOCR
ocr = RapidOCR()
result, _ = ocr(img)
print(f'Chat area OCR ({len(result or [])} items):')
if result:
    for r in result:
        box = r[0]
        ys = [p[1] for p in box]
        print(f'  "{r[1]}" ({r[2]:.2f}) @ y={min(ys):.0f}-{max(ys):.0f}')

# Show where current ratio places the input box
inp_x, inp_y = wx._chat_input_pos()
print(f'\nCurrent input pos: ({inp_x}, {inp_y})')
print(f'Relative to window: ({inp_x - left}, {inp_y - top})')
print(f'As ratio: x={((inp_x - left) / w):.2f} y={((inp_y - top) / h):.2f}')
