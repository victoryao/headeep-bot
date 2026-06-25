"""
FastAPI 本地 Web 控制台 + 桌面原生窗口
嵌入 bot 进程，提供任务管理 Web UI 和 REST API
支持 pywebview 原生窗口 + pystray 系统托盘（即插即用，无依赖时降级为纯 Web）
"""
from __future__ import annotations

import os
import sys
import threading
import time
from loguru import logger

try:
    from fastapi import FastAPI
    from fastapi.staticfiles import StaticFiles
    from fastapi.responses import FileResponse
    from fastapi.middleware.cors import CORSMiddleware
    import uvicorn
    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False
    logger.warning("fastapi/uvicorn 未安装，Web 控制台不可用。请运行: pip install fastapi uvicorn")

# pywebview（桌面原生窗口，可选）
try:
    import webview
    HAS_WEBVIEW = True
except ImportError:
    HAS_WEBVIEW = False

# pystray（系统托盘，可选）
try:
    import pystray
    from PIL import Image, ImageDraw, ImageFont
    HAS_TRAY = True
except ImportError:
    HAS_TRAY = False


# 全局引用（供 API 路由访问 bot 实例）
_bot_ctx: dict = {}
_window = None          # pywebview 窗口引用
_tray_icon = None       # pystray 托盘图标引用
_server_started = threading.Event()


def get_bot_ctx() -> dict:
    return _bot_ctx


def create_app(bot_ctx: dict) -> "FastAPI":
    """创建 FastAPI 应用"""
    if not HAS_FASTAPI:
        raise RuntimeError("fastapi 未安装")

    app = FastAPI(title="headeep-bot 控制台", version="1.0.0")

    # CORS 全放开（本地访问）
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 保存 bot 上下文
    global _bot_ctx
    _bot_ctx = bot_ctx

    # 注册 API 路由
    from api.task_api import router as task_router
    from api.bot_api import router as bot_router
    app.include_router(task_router, prefix="/api")
    app.include_router(bot_router, prefix="/api")

    # 挂载 Vue 前端静态文件
    web_dist = os.path.join(os.path.dirname(os.path.dirname(__file__)), "web", "dist")
    if os.path.isdir(web_dist):
        app.mount("/assets", StaticFiles(directory=os.path.join(web_dist, "assets")), name="assets")

        @app.get("/{full_path:path}")
        async def serve_spa(full_path: str):
            # API 路由已在上面注册，这里只处理前端路由
            file_path = os.path.join(web_dist, full_path)
            if full_path and os.path.isfile(file_path):
                return FileResponse(file_path)
            return FileResponse(os.path.join(web_dist, "index.html"))

        logger.info("Web 控制台前端已加载: {}", web_dist)
    else:
        @app.get("/")
        async def index():
            return {
                "message": "headeep-bot Web 控制台",
                "docs": "/docs",
                "note": "前端未构建，请运行: cd web && npm run build"
            }

        logger.warning("Web 前端未构建: {} 不存在", web_dist)

    return app


# ── 托盘图标生成 ────────────────────────────────────────

def _create_tray_icon_image() -> "Image.Image":
    """生成一个简洁的蓝色 H 图标作为托盘图标"""
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # 蓝色圆角矩形背景
    draw.rounded_rectangle([2, 2, 62, 62], radius=12, fill=(59, 109, 226, 255))
    # 白色 H 字母
    try:
        font = ImageFont.truetype("arial.ttf", 36)
    except Exception:
        font = ImageFont.load_default()
    # 居中绘制 H
    bbox = draw.textbbox((0, 0), "H", font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = (64 - tw) // 2 - bbox[0]
    ty = (64 - th) // 2 - bbox[1]
    draw.text((tx, ty), "H", fill=(255, 255, 255, 255), font=font)
    return img


# ── 系统托盘 ────────────────────────────────────────────

def _start_system_tray(port: int):
    """启动系统托盘图标（在独立线程中运行）"""
    if not HAS_TRAY:
        return

    icon_image = _create_tray_icon_image()

    def on_show(icon, item):
        """显示/隐藏窗口"""
        global _window
        if _window:
            if _window.hidden:
                _window.restore()
                _window.show()
            else:
                _window.hide()

    def on_open_browser(icon, item):
        """在浏览器中打开"""
        import webbrowser
        webbrowser.open(f"http://localhost:{port}")

    def on_quit(icon, item):
        """退出程序"""
        icon.stop()
        logger.info("用户通过托盘退出程序")
        os._exit(0)

    menu = pystray.Menu(
        pystray.MenuItem("显示 / 隐藏", on_show, default=True),
        pystray.MenuItem("在浏览器中打开", on_open_browser),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("退出", on_quit),
    )

    global _tray_icon
    _tray_icon = pystray.Icon(
        name="headeep-bot",
        icon=icon_image,
        title="HeadeepBot 控制台",
        menu=menu,
    )

    # 在非守护线程中运行，以便 on_quit 可以退出
    t = threading.Thread(target=_tray_icon.run, name="tray-icon", daemon=True)
    t.start()
    logger.info("系统托盘已启动")


# ── pywebview 窗口 ──────────────────────────────────────

def _start_webview_window(port: int):
    """启动 pywebview 原生窗口"""
    if not HAS_WEBVIEW:
        return

    global _window
    _window = webview.create_window(
        title="HeadeepBot 控制台",
        url=f"http://localhost:{port}",
        width=1020,
        height=720,
        min_size=(800, 500),
        text_select=True,
    )

    # webview.start() 是阻塞的，需要在主线程或专用线程运行
    # 在 Windows 上，CEFLite 引擎允许在非主线程运行
    webview.start(debug=False)


# ── 主入口 ──────────────────────────────────────────────

# ── PyQt6 GUI ─────────────────────────────────────────

def start_gui(bot_ctx: dict):
    """
    Launch the PyQt6 native GUI (must be called from the main thread).
    Keeps pystray system tray integration.

    Args:
        bot_ctx: dict with keys: wechat, client, task_scheduler, task_store, config
    """
    # Start system tray (background thread)
    if HAS_TRAY:
        _start_system_tray_gui(bot_ctx)
    else:
        logger.debug("pystray 未安装，跳过系统托盘。安装: pip install pystray Pillow")

    # Launch PyQt6 window (blocks on main thread)
    from PyQt6.QtWidgets import QApplication
    from gui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    window = MainWindow(bot_ctx)
    window.show()
    logger.info("PyQt6 GUI 已启动")

    # This blocks until the window is closed
    app.exec()


def _start_system_tray_gui(bot_ctx: dict):
    """Start system tray for the GUI mode."""
    if not HAS_TRAY:
        return

    icon_image = _create_tray_icon_image()

    def on_show(icon, item):
        """Show/hide GUI window - requires QApplication reference."""
        from PyQt6.QtWidgets import QApplication
        qapp = QApplication.instance()
        if qapp:
            for w in qapp.topLevelWidgets():
                if hasattr(w, 'show') and hasattr(w, 'hide'):
                    if w.isVisible():
                        w.hide()
                    else:
                        w.show()
                        w.raise_()
                        w.activateWindow()

    def on_quit(icon, item):
        """Quit the application."""
        icon.stop()
        logger.info("用户通过托盘退出程序")
        from PyQt6.QtWidgets import QApplication
        qapp = QApplication.instance()
        if qapp:
            qapp.quit()
        else:
            os._exit(0)

    menu = pystray.Menu(
        pystray.MenuItem("显示 / 隐藏", on_show, default=True),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("退出", on_quit),
    )

    global _tray_icon
    _tray_icon = pystray.Icon(
        name="headeep-bot",
        icon=icon_image,
        title="HeadeepBot 控制台",
        menu=menu,
    )

    t = threading.Thread(target=_tray_icon.run, name="tray-icon", daemon=True)
    t.start()
    logger.info("系统托盘已启动（GUI 模式）")


# ── Web console (legacy, optional) ─────────────────────

def start_web_console(wechat, client, task_scheduler, config: dict, port: int = 5800):
    """
    启动 Web 控制台 + 桌面窗口 + 系统托盘

    优先级：
    1. FastAPI 服务（必须启动）
    2. pywebview 原生窗口（可选，无依赖时降级）
    3. pystray 系统托盘（可选，无依赖时降级）
    4. 都没有时提示用户在浏览器中访问

    Args:
        wechat: WeChatWin 实例
        client: HeadeepClient 实例
        task_scheduler: TaskScheduler 实例
        config: 完整配置 dict
        port: 监听端口
    """
    if not HAS_FASTAPI:
        logger.warning("跳过 Web 控制台启动（fastapi 未安装）")
        return

    from core.task_store import TaskStore

    task_store = TaskStore(config.get("task_store_path", "data/tasks.db"))

    bot_ctx = {
        "wechat": wechat,
        "client": client,
        "task_scheduler": task_scheduler,
        "task_store": task_store,
        "config": config,
    }

    app = create_app(bot_ctx)

    # 1. 启动 FastAPI 服务（后台线程）
    def run_server():
        try:
            uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
        except Exception as e:
            logger.error("Web 控制台启动失败: {}", e)

    server_thread = threading.Thread(target=run_server, name="web-console", daemon=True)
    server_thread.start()
    logger.info("Web 控制台服务已启动: http://localhost:{}", port)

    # 等待服务就绪
    time.sleep(0.5)

    # 2. 启动系统托盘（后台线程）
    if HAS_TRAY:
        _start_system_tray(port)
    else:
        logger.debug("pystray 未安装，跳过系统托盘。安装: pip install pystray Pillow")

    # 3. 启动 pywebview 原生窗口（后台线程）
    if HAS_WEBVIEW:
        wv_thread = threading.Thread(
            target=_start_webview_window,
            args=(port,),
            name="webview-window",
            daemon=True,
        )
        wv_thread.start()
        logger.info("桌面窗口已启动（pywebview）")
    else:
        logger.info("pywebview 未安装，使用浏览器访问: http://localhost:{}", port)
        logger.info("安装桌面窗口: pip install pywebview")
