"""Test: click sidebar directly then analyze chat layout"""
import sys
sys.path.insert(0, '.')
from core.wechat_vision import WeChatVision
import pyautogui
import time
from PIL import Image

wx = WeChatVision()
wx.connect()
left, top, w, h = wx._get_window_rect()
print(f'Window: left={left} top={top} w={w} h={h}')

# Full window screenshot BEFORE clicking
img_before = pyautogui.screenshot(region=(left, top, w, h))
img_before.save('debug_shots/before_click.png')

# Double-click on 姚强 in sidebar to ensure it opens
yao_x = left + 200  # approx sidebar x
yao_y = top + 160   # 姚强 is near top of list
pyautogui.click(yao_x, yao_y)
time.sleep(0.5)
pyautogui.click(yao_x, yao_y)
time.sleep(2)

# Full window screenshot AFTER clicking
img_after = pyautogui.screenshot(region=(left, top, w, h))
img_after.save('debug_shots/after_click.png')

# OCR the full window to see ALL text
from rapidocr_onnxruntime import RapidOCR
ocr = RapidOCR()
result, _ = ocr(img_after)
print(f'\nFull window OCR ({len(result or [])} items):')
if result:
    for r in result:
        box = r[0]
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        # Only show items in the chat area (right portion)
        avg_x = sum(xs) / len(xs)
        if avg_x > w * 0.3:  # right of sidebar
            print(f'  "{r[1]}" ({r[2]:.2f}) @ x={min(xs):.0f}-{max(xs):.0f} y={min(ys):.0f}-{max(ys):.0f}')

# Also check pixel colors at different y positions in the chat area
# to find the input box boundary
chat_x = w // 2  # center of chat area
print(f'\nPixel scan at x={chat_x} (relative to window):')
pixels = img_after.load()
for y_pct in [0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95]:
    py = int(h * y_pct)
    r, g, b = pixels[chat_x, py][:3]
    print(f'  y={y_pct:.2f} ({py}px): RGB=({r},{g},{b})')
