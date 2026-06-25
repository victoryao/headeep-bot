"""5轮连续测试 open_session + send_message 稳定性"""
import sys, io, time
sys.path.insert(0, '.')
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from core.wechat_vision import WeChatVision

ROUNDS = 5
wx = WeChatVision(label="stability_test")
wx.connect()
print(f"[INIT] 窗口: {wx._window.width}x{wx._window.height}, HID: {wx._hid is not None}")

success = 0
fail = 0

for i in range(1, ROUNDS + 1):
    t0 = time.time()
    print(f"\n===== 第 {i}/{ROUNDS} 轮 =====")
    
    ok1 = wx.open_session("姚强")
    t1 = time.time()
    print(f"  open_session: {ok1} ({t1-t0:.1f}s)")
    
    if ok1:
        ok2 = wx.send_message(f"稳定性测试第{i}轮")
        t2 = time.time()
        print(f"  send_message: {ok2} ({t2-t1:.1f}s)")
        if ok2:
            success += 1
        else:
            fail += 1
    else:
        fail += 1
    
    # 短暂冷却
    time.sleep(0.5)

print(f"\n===== 结果: {success}/{ROUNDS} 成功, {fail}/{ROUNDS} 失败 =====")
wx._window.close()
print("[DONE]")
