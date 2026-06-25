"""Test: activate window first, then click to open chat"""
import sys
sys.path.insert(0, '.')
from core.wechat_vision import WeChatVision
import pyautogui
import time

wx = WeChatVision()
wx.connect()

# IMPORTANT: activate window first
wx._activate_window()
time.sleep(0.5)

left, top, w, h = wx._get_window_rect()
print(f'Window: left={left} top={top} w={w} h={h}')

# Screenshot before
img = pyautogui.screenshot(region=(left, top, w, h))
img.save('debug_shots/step0_activated.png')

# Now click on 姚强 - use _click method (the same one open_session uses)
# From earlier OCR, 姚强 is around y=141-170 relative to window
yao_x = left + 200
yao_y = top + 155
print(f'Clicking 姚强 at ({yao_x}, {yao_y})')
wx._click(yao_x, yao_y)
time.sleep(2)

# Screenshot after
img = pyautogui.screenshot(region=(left, top, w, h))
img.save('debug_shots/step1_after_click.png')

# Now scan for the input box
from rapidocr_onnxruntime import RapidOCR
ocr = RapidOCR()
result, _ = ocr(img)
print(f'\nOCR after click ({len(result or [])} items):')
if result:
    for r in result:
        box = r[0]
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        avg_x = sum(xs) / len(xs)
        if avg_x > w * 0.3:
            print(f'  "{r[1]}" ({r[2]:.2f}) @ x={min(xs):.0f}-{max(xs):.0f} y={min(ys):.0f}-{max(ys):.0f}')

# Pixel scan at chat center
pixels = img.load()
chat_x = w * 2 // 3
print(f'\nPixel scan at x={int(chat_x)} (in chat area):')
prev_bright = None
for y_pct_100 in range(50, 96, 2):
    y_pct = y_pct_100 / 100.0
    py = int(h * y_pct)
    px = int(chat_x)
    r, g, b = pixels[px, py][:3]
    bright = (r + g + b) / 3
    marker = ''
    if prev_bright is not None and abs(bright - prev_bright) > 20:
        marker = ' <-- TRANSITION'
    prev_bright = bright
    print(f'  y={y_pct:.2f} ({py}px): RGB=({r},{g},{b}) bright={bright:.0f}{marker}')
