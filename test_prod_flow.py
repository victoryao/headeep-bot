"""直接测试 wechat_vision 模块：open_session + send_message"""
import sys
import io
sys.path.insert(0, '.')
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from core.wechat_vision import WeChatVision

wx = WeChatVision(label="test")
wx.connect()

print(f"[OK] 连接成功, 窗口: {wx._window.width}x{wx._window.height}")

# 搜索姚强
print("[1] 打开会话 姚强...")
ok = wx.open_session("姚强")
print(f"[OK] open_session: {ok}")

if ok:
    # 发消息
    print("[2] 发送消息...")
    ok2 = wx.send_message("生产代码测试你好")
    print(f"[OK] send_message: {ok2}")
else:
    print("[FAIL] open_session 失败")

wx.disconnect()
print("[DONE]")
