"""测试OCR能否在已打开聊天的截图上找到"发送"按钮"""
from rapidocr_onnxruntime import RapidOCR
from PIL import Image

ocr = RapidOCR()
img = Image.open('debug_shots/after_pyautogui_click.png')
print(f"图片大小: {img.size}")

result, _ = ocr(img)
print(f"OCR 共找到 {len(result or [])} 个文本块")

print("\n--- 底部30%区域文本 ---")
bottom_threshold = img.height * 0.7
for r in (result or []):
    ys = [p[1] for p in r[0]]
    if min(ys) > bottom_threshold:
        print(f'  "{r[1]}" @ y={min(ys):.0f}-{max(ys):.0f} x={min(p[0] for p in r[0]):.0f}-{max(p[0] for p in r[0]):.0f}')

print("\n--- 查找'发送' ---")
found = False
for r in (result or []):
    if '发送' in r[1]:
        found = True
        box = r[0]
        print(f'  找到: "{r[1]}" @ {box}')
if not found:
    print("  未找到!")

print("\n--- 所有OCR结果 ---")
for r in (result or []):
    text = r[1].strip()
    box = r[0]
    xs = [p[0] for p in box]
    ys = [p[1] for p in box]
    print(f'  "{text}" @ x={min(xs):.0f}-{max(xs):.0f} y={min(ys):.0f}-{max(ys):.0f}')
