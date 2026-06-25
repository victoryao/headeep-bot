"""
Main window -- sidebar + content area with chat log.
Narrower layout: sidebar (160px) | task pages | chat log (always visible).
"""
from __future__ import annotations

import threading
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFrame, QStackedWidget, QSplitter,
    QSizePolicy,
)
from loguru import logger

from gui import styles as S
from gui.task_list_page import TaskListPage
from gui.task_form_page import TaskFormPage
from gui.chat_log_page import ChatLogPage
from gui.login_page import LoginPage


class MainWindow(QMainWindow):
    """HeadeepBot main GUI window."""

    def __init__(self, bot_ctx: dict, parent=None):
        super().__init__(parent)
        self.bot_ctx = bot_ctx
        self.task_store = bot_ctx["task_store"]
        self._main_built = False  # Track if main content has been built

        self.setWindowTitle("HeadeepBot")
        self.resize(860, 680)
        self.setMinimumSize(700, 450)
        self.setStyleSheet(f"background: {S.BG_MAIN};")

        self._build_root_stack()

    def _build_root_stack(self):
        """Build the top-level stacked widget: login page -> main content."""
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)

        self._root_stack = QStackedWidget()

        # Check if already authenticated (e.g. from main.py ensure_login)
        existing_client = self.bot_ctx.get("client")
        already_auth = (
            existing_client
            and hasattr(existing_client, 'is_authenticated')
            and existing_client.is_authenticated
        )

        if already_auth:
            # Skip login, go directly to main content
            logger.info("已有认证客户端，跳过登录页")
            self._login_page = None
            self._main_placeholder = QWidget()
            self._root_stack.addWidget(self._main_placeholder)
            # Build main content immediately
            self._on_login_success(existing_client)
        else:
            # Page 0: Login page
            config = self.bot_ctx.get("config", {})
            self._login_page = LoginPage(config)
            self._login_page.authenticated.connect(self._on_login_success)
            self._root_stack.addWidget(self._login_page)

            # Page 1: placeholder (main content built lazily)
            self._main_placeholder = QWidget()
            self._root_stack.addWidget(self._main_placeholder)

        layout.addWidget(self._root_stack)

        # Start polling/callbacks if already authenticated
        if already_auth:
            pass  # Already handled in _on_login_success

    def _on_login_success(self, client):
        """Handle successful login: build main UI and switch to it."""
        logger.info("登录成功，切换到主界面")
        self.bot_ctx["client"] = client
        # Update auto-reply task with the new client
        task = self.bot_ctx.get("auto_reply_task")
        if task:
            task.set_client(client)
            task.start_if_ready()
        self._build_main_content()
        self._root_stack.setCurrentIndex(1)
        self._start_status_polling()
        self._register_reply_callback()

    def _build_main_content(self):
        """Build the main content UI (sidebar + splitter) after login."""
        if self._main_built:
            return
        self._main_built = True

        # Remove placeholder and add real content
        self._root_stack.removeWidget(self._main_placeholder)
        self._main_placeholder.deleteLater()

        main_page = QWidget()
        main_layout = QHBoxLayout(main_page)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ── Left sidebar ──────────────────────────────
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(160)
        sidebar.setStyleSheet(S.SIDEBAR_STYLE)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.setSpacing(0)

        # Logo
        logo = QLabel("HeadeepBot")
        logo.setObjectName("logo")
        logo.setStyleSheet(
            f"font-size:16px; font-weight:bold; color:{S.PRIMARY};"
            f"padding:14px 10px 4px 10px;"
        )
        side_layout.addWidget(logo)

        subtitle = QLabel("智能自动化")
        subtitle.setStyleSheet(
            f"font-size:10px; color:{S.TEXT_LIGHT}; padding:0 10px 10px 10px; border:none;"
        )
        side_layout.addWidget(subtitle)

        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {S.BORDER};")
        sep.setFixedHeight(1)
        side_layout.addWidget(sep)

        side_layout.addSpacing(6)

        # ── Monitoring toggle switch ───────────────
        self._toggle_frame = QFrame()
        self._toggle_frame.setStyleSheet(
            f"background: {S.BG_MAIN}; border-radius:8px; margin:2px 6px;"
        )
        toggle_layout = QVBoxLayout(self._toggle_frame)
        toggle_layout.setContentsMargins(10, 6, 10, 6)
        toggle_layout.setSpacing(3)

        toggle_label = QLabel("视觉监控")
        toggle_label.setStyleSheet(
            f"color:{S.TEXT_DARK}; font-size:11px; font-weight:bold; border:none;"
        )
        toggle_layout.addWidget(toggle_label)

        toggle_desc = QLabel("开启后自动识别消息")
        toggle_desc.setStyleSheet(
            f"color:{S.TEXT_LIGHT}; font-size:9px; border:none;"
        )
        toggle_layout.addWidget(toggle_desc)

        self._toggle_btn = QPushButton("● 监控中")
        self._toggle_btn.setStyleSheet(S.TOGGLE_ON_STYLE)
        self._toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._toggle_btn.clicked.connect(self._on_toggle_monitoring)
        toggle_layout.addWidget(self._toggle_btn)

        side_layout.addWidget(self._toggle_frame)

        side_layout.addSpacing(6)

        # Separator
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet(f"color: {S.BORDER};")
        sep2.setFixedHeight(1)
        side_layout.addWidget(sep2)

        side_layout.addSpacing(6)

        # Nav buttons
        self._nav_task = QPushButton("📋 任务管理")
        self._nav_task.setCheckable(True)
        self._nav_task.setChecked(True)
        self._nav_task.setStyleSheet(S.NAV_BUTTON_STYLE)
        self._nav_task.clicked.connect(lambda: self._navigate(0))
        side_layout.addWidget(self._nav_task)

        self._nav_strategy = QPushButton("⚙️ 回复策略")
        self._nav_strategy.setCheckable(True)
        self._nav_strategy.setStyleSheet(S.NAV_BUTTON_STYLE)
        self._nav_strategy.clicked.connect(self._show_strategy_placeholder)
        side_layout.addWidget(self._nav_strategy)

        side_layout.addStretch()

        # Bot status
        self._status_label = QLabel("● 检测中...")
        self._status_label.setObjectName("status")
        self._status_label.setStyleSheet(S.STATUS_STYLE)
        self._status_label.setWordWrap(True)
        side_layout.addWidget(self._status_label)

        # Exit button
        self._exit_btn = QPushButton("✕ 退出程序")
        self._exit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._exit_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {S.TEXT_LIGHT}; border: none;"
            f" font-size: 11px; padding: 6px 10px; text-align: left; border-radius: 4px; }}"
            f"QPushButton:hover {{ background: {S.BORDER}; color: #e74c3c; }}"
        )
        self._exit_btn.clicked.connect(self._on_exit)
        side_layout.addWidget(self._exit_btn)

        # Version
        ver_label = QLabel("v2.0")
        ver_label.setStyleSheet(
            f"color:{S.TEXT_LIGHT}; font-size:9px; padding:2px 10px 6px 10px; border:none;"
        )
        side_layout.addWidget(ver_label)

        main_layout.addWidget(sidebar)

        # ── Right content area (splitter) ─────────────
        self._splitter = QSplitter(Qt.Orientation.Horizontal)
        self._splitter.setStyleSheet(
            f"QSplitter::handle {{ background: {S.BORDER}; width: 1px; }}"
        )

        # Left pane: stacked pages
        self._stack = QStackedWidget()
        self._stack.setStyleSheet(f"background: {S.BG_MAIN};")

        self._task_list_page = TaskListPage(self.task_store, self.bot_ctx)
        self._task_list_page.create_task.connect(self._on_create_task)
        self._task_list_page.edit_task.connect(self._on_edit_task)
        self._stack.addWidget(self._task_list_page)

        self._task_form_page = TaskFormPage(self.task_store)
        self._task_form_page.go_back.connect(self._on_form_back)
        self._stack.addWidget(self._task_form_page)

        self._strategy_placeholder = self._make_placeholder_page("回复策略（开发中）")
        self._stack.addWidget(self._strategy_placeholder)

        self._splitter.addWidget(self._stack)

        # Right pane: Chat log
        self._chat_log_page = ChatLogPage()
        self._splitter.addWidget(self._chat_log_page)

        self._splitter.setSizes([420, 280])
        self._splitter.setStretchFactor(0, 3)
        self._splitter.setStretchFactor(1, 2)

        main_layout.addWidget(self._splitter, 1)

        # Replace placeholder in root stack
        self._root_stack.addWidget(main_page)

    def _make_placeholder_page(self, text: str) -> QWidget:
        w = QWidget()
        w.setStyleSheet(f"background: {S.BG_MAIN};")
        layout = QVBoxLayout(w)
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet(f"color:{S.TEXT_LIGHT}; font-size:16px;")
        layout.addWidget(lbl)
        return w

    def _on_exit(self):
        """Clean shutdown: stop tasks, close connections, quit app."""
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QTimer
        logger.info("用户点击退出")
        # Stop auto-reply task
        task = self.bot_ctx.get("auto_reply_task")
        if task:
            task.stop()
        # Stop scheduler
        scheduler = self.bot_ctx.get("task_scheduler")
        if scheduler:
            scheduler.stop()
        # Close headeep client
        client = self.bot_ctx.get("client")
        if client:
            client.close()
        # Quit application
        QApplication.quit()

    def _on_toggle_monitoring(self):
        """Toggle auto-reply monitoring on/off."""
        task = self.bot_ctx.get("auto_reply_task")
        if not task:
            logger.warning("自动回复任务未初始化")
            return

        if task.is_monitoring:
            task.pause()
            self._toggle_btn.setText("○ 已关闭")
            self._toggle_btn.setStyleSheet(S.TOGGLE_OFF_STYLE)
            logger.info("用户关闭了视觉监控")
        else:
            task.resume()
            self._toggle_btn.setText("● 监控中")
            self._toggle_btn.setStyleSheet(S.TOGGLE_ON_STYLE)
            logger.info("用户开启了视觉监控")

    # ── Reply callback ────────────────────────────────

    def _register_reply_callback(self):
        """Register chat log as a callback for auto-reply Q&A events and log messages."""
        task = self.bot_ctx.get("auto_reply_task")
        if task:
            task.register_reply_callback(self._chat_log_page.append_entry)
            task.register_log_callback(self._chat_log_page.append_log_message)
            logger.info("已注册对话记录和日志回调")

    # ── Navigation ────────────────────────────────────

    def _navigate(self, index: int):
        self._stack.setCurrentIndex(index)
        if index == 0:
            self._nav_task.setChecked(True)
            self._nav_strategy.setChecked(False)
            self._task_list_page.refresh()

    def _show_strategy_placeholder(self):
        self._navigate(2)
        self._nav_task.setChecked(False)
        self._nav_strategy.setChecked(True)

    def _on_create_task(self, task_type: str):
        self._task_form_page.setup_for_create(task_type)
        self._navigate(1)
        self._nav_task.setChecked(True)
        self._nav_strategy.setChecked(False)

    def _on_edit_task(self, task: dict):
        self._task_form_page.setup_for_edit(task)
        self._navigate(1)
        self._nav_task.setChecked(True)
        self._nav_strategy.setChecked(False)

    def _on_form_back(self):
        self._navigate(0)

    # ── Bot status polling ────────────────────────────

    def _start_status_polling(self):
        """Poll WeChat connection status every 15 seconds."""
        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._check_bot_status)
        self._status_timer.start(15000)
        # Initial check
        QTimer.singleShot(500, self._check_bot_status)

    def _check_bot_status(self):
        """Check WeChat connection + monitoring state in a background thread."""
        def _check():
            try:
                wechat = self.bot_ctx.get("wechat")
                if wechat and hasattr(wechat, "is_connected"):
                    connected = wechat.is_connected()
                elif wechat and hasattr(wechat, "connect"):
                    connected = wechat._window is not None
                else:
                    connected = False

                # Check monitoring state
                task = self.bot_ctx.get("auto_reply_task")
                monitoring = task.is_monitoring if task else False

                if connected:
                    sessions = []
                    try:
                        sessions = wechat.get_session_list() if hasattr(wechat, "get_session_list") else []
                    except Exception:
                        pass
                    mon_text = "监控中" if monitoring else "已暂停"
                    msg = f"● 已连接 ({len(sessions)}) | {mon_text}"
                    self._update_status_signal(True, msg)
                else:
                    self._update_status_signal(False, "○ 微信未连接")
            except Exception as e:
                self._update_status_signal(False, f"○ 异常: {e}")

        t = threading.Thread(target=_check, daemon=True)
        t.start()

    def _update_status_signal(self, connected: bool, msg: str):
        """Thread-safe status update via QTimer.singleShot."""
        def _update():
            color = S.SUCCESS if connected else S.DANGER
            self._status_label.setText(msg)
            self._status_label.setStyleSheet(
                f"font-size:11px; color:{color}; padding:8px 12px;"
            )
        QTimer.singleShot(0, _update)

    def closeEvent(self, event):
        """Handle window close (X button) with cleanup."""
        self._on_exit()
        event.accept()
