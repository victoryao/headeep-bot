"""
Login page -- storeId / username / password authentication.
Blocks access to the main UI until login succeeds.
"""
from __future__ import annotations

import threading
from PyQt6.QtCore import Qt, pyqtSignal, QObject
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QLineEdit, QFrame, QSizePolicy, QMessageBox,
)
from loguru import logger

from gui import styles as S


class _LoginSignal(QObject):
    """Thread-safe signal for login result from background thread."""
    login_success = pyqtSignal(object)  # HeadeepClient
    login_failed = pyqtSignal(str)      # error message


class LoginPage(QWidget):
    """Login form centered on screen."""

    # Emitted when login succeeds, passing the authenticated HeadeepClient
    authenticated = pyqtSignal(object)

    def __init__(self, config: dict, parent=None):
        super().__init__(parent)
        self.config = config
        self._signal = _LoginSignal()
        self._signal.login_success.connect(self._on_login_success)
        self._signal.login_failed.connect(self._on_login_failed)
        self._build_ui()
        self._prefill_from_config()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.setStyleSheet(f"background: {S.BG_MAIN};")

        # Center the login card
        root.addStretch(2)

        center_row = QHBoxLayout()
        center_row.addStretch(1)

        # Login card
        card = QFrame()
        card.setFixedWidth(380)
        card.setStyleSheet(
            f"background: {S.BG_CARD}; border: 1px solid {S.BORDER};"
            f"border-radius: 16px;"
        )
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(32, 28, 32, 28)
        card_layout.setSpacing(16)

        # Logo
        logo = QLabel("HeadeepBot")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet(
            f"font-size: 24px; font-weight: bold; color: {S.PRIMARY};"
            f"border: none; padding-bottom: 2px;"
        )
        card_layout.addWidget(logo)

        subtitle = QLabel("请登录以继续")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet(
            f"font-size: 13px; color: {S.TEXT_SECONDARY}; border: none;"
        )
        card_layout.addWidget(subtitle)

        card_layout.addSpacing(8)

        # StoreId
        storeid_label = QLabel("商户 ID (Store ID)")
        storeid_label.setStyleSheet(
            f"font-size: 12px; font-weight: bold; color: {S.TEXT_DARK}; border: none;"
        )
        card_layout.addWidget(storeid_label)

        self._storeid_input = QLineEdit()
        self._storeid_input.setPlaceholderText("输入商户 ID")
        self._storeid_input.setStyleSheet(self._input_style())
        self._storeid_input.setFixedHeight(40)
        card_layout.addWidget(self._storeid_input)

        # Username
        user_label = QLabel("用户名")
        user_label.setStyleSheet(
            f"font-size: 12px; font-weight: bold; color: {S.TEXT_DARK}; border: none;"
        )
        card_layout.addWidget(user_label)

        self._username_input = QLineEdit()
        self._username_input.setPlaceholderText("输入用户名")
        self._username_input.setStyleSheet(self._input_style())
        self._username_input.setFixedHeight(40)
        card_layout.addWidget(self._username_input)

        # Password
        pass_label = QLabel("密码")
        pass_label.setStyleSheet(
            f"font-size: 12px; font-weight: bold; color: {S.TEXT_DARK}; border: none;"
        )
        card_layout.addWidget(pass_label)

        self._password_input = QLineEdit()
        self._password_input.setPlaceholderText("输入密码")
        self._password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._password_input.setStyleSheet(self._input_style())
        self._password_input.setFixedHeight(40)
        self._password_input.returnPressed.connect(self._do_login)
        card_layout.addWidget(self._password_input)

        card_layout.addSpacing(4)

        # Login button
        self._login_btn = QPushButton("登 录")
        self._login_btn.setStyleSheet(S.PRIMARY_BUTTON)
        self._login_btn.setFixedHeight(44)
        self._login_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._login_btn.clicked.connect(self._do_login)
        card_layout.addWidget(self._login_btn)

        # Error label (hidden by default)
        self._error_label = QLabel("")
        self._error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._error_label.setWordWrap(True)
        self._error_label.setStyleSheet(
            f"font-size: 12px; color: {S.DANGER}; border: none; padding: 4px 0;"
        )
        self._error_label.hide()
        card_layout.addWidget(self._error_label)

        center_row.addWidget(card)
        center_row.addStretch(1)
        root.addLayout(center_row)

        root.addStretch(3)

    def _prefill_from_config(self):
        """Pre-fill fields from config/settings.yaml."""
        auth_cfg = self.config.get("auth", {})
        store_id = str(auth_cfg.get("store_id", ""))
        username = auth_cfg.get("username", "")
        if store_id:
            self._storeid_input.setText(store_id)
        if username:
            self._username_input.setText(username)
        # Don't pre-fill password for security

    def _input_style(self) -> str:
        return (
            f"QLineEdit {{"
            f"border: 1px solid {S.BORDER}; border-radius: 8px;"
            f"padding: 8px 14px; font-size: 14px; color: {S.TEXT_DARK};"
            f"background: {S.BG_CARD};"
            f"}}"
            f"QLineEdit:focus {{"
            f"border: 1px solid {S.PRIMARY};"
            f"}}"
        )

    def _do_login(self):
        """Validate inputs and attempt login in background thread."""
        store_id = self._storeid_input.text().strip()
        username = self._username_input.text().strip()
        password = self._password_input.text().strip()

        if not store_id or not username or not password:
            self._show_error("请填写所有字段")
            return

        # Disable button while logging in
        self._login_btn.setEnabled(False)
        self._login_btn.setText("登录中...")
        self._error_label.hide()

        # Run login in background thread to avoid blocking UI
        def _login_thread():
            try:
                from ai.headeep_client import HeadeepClient

                server_cfg = self.config.get("server", {})
                host = server_cfg.get("host", "http://localhost")
                port = server_cfg.get("port", 80)
                timeout = server_cfg.get("timeout", 60)

                client = HeadeepClient(
                    host=host, port=port, timeout=timeout
                )

                if client.login(store_id, username, password):
                    store_name = ""
                    if client.user_info:
                        store_name = client.user_info.get("storeName", "")
                    logger.info("GUI 登录成功 - storeId: {}, 商户: {}",
                                client.store_id, store_name)
                    self._signal.login_success.emit(client)
                else:
                    self._signal.login_failed.emit("登录失败，请检查 Store ID、用户名和密码")
            except Exception as e:
                logger.error("GUI 登录异常: {}", e)
                self._signal.login_failed.emit(f"登录异常: {e}")

        t = threading.Thread(target=_login_thread, daemon=True)
        t.start()

    def _on_login_success(self, client):
        """Handle successful login."""
        self._login_btn.setEnabled(True)
        self._login_btn.setText("✓ 登录成功")
        self.authenticated.emit(client)

    def _on_login_failed(self, error_msg: str):
        """Handle failed login."""
        self._login_btn.setEnabled(True)
        self._login_btn.setText("登 录")
        self._show_error(error_msg)

    def _show_error(self, msg: str):
        self._error_label.setText(msg)
        self._error_label.show()
