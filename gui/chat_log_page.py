"""
Chat log page -- real-time Q&A display.
Shows incoming messages and AI replies as they happen during monitoring.
"""
from __future__ import annotations

from datetime import datetime
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QScrollArea, QFrame, QSizePolicy,
)
from loguru import logger

from gui import styles as S


class _ChatSignal(QObject):
    """Thread-safe signal for appending chat messages from background thread."""
    message_received = pyqtSignal(str, str, str)  # session, user_msg, ai_reply
    log_message_received = pyqtSignal(str, str)  # level, message


class ChatLogPage(QWidget):
    """Real-time chat log showing Q&A pairs as they happen."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._max_entries = 200  # Keep last 200 Q&A pairs
        self._entry_count = 0
        self._build_ui()
        self._setup_signal()

    def _setup_signal(self):
        """Set up thread-safe signal for cross-thread updates."""
        self._signal = _ChatSignal()
        self._signal.message_received.connect(self._append_entry_gui)
        self._signal.log_message_received.connect(self._append_log_gui)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header
        header_frame = QFrame()
        header_frame.setStyleSheet(
            f"background: {S.BG_CARD}; border-bottom: 1px solid {S.BORDER};"
        )
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(14, 8, 14, 8)

        title = QLabel("💬 对话记录")
        title.setStyleSheet(
            f"font-size:14px; font-weight:bold; color:{S.TEXT_DARK}; border:none;"
        )
        header_layout.addWidget(title)

        self._count_label = QLabel("")
        self._count_label.setStyleSheet(
            f"font-size:11px; color:{S.TEXT_LIGHT}; border:none;"
        )
        header_layout.addWidget(self._count_label)
        header_layout.addStretch()

        clear_btn = QLabel("清空")
        clear_btn.setStyleSheet(
            f"color:{S.TEXT_LIGHT}; font-size:11px; border:none; padding:2px 6px;"
        )
        clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_btn.mousePressEvent = lambda e: self._clear_log()
        header_layout.addWidget(clear_btn)

        root.addWidget(header_frame)

        # Scroll area
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet(S.SCROLL_AREA_STYLE)

        self._container = QWidget()
        self._container.setStyleSheet(f"background: {S.BG_MAIN};")
        self._layout = QVBoxLayout(self._container)
        self._layout.setContentsMargins(10, 8, 10, 8)
        self._layout.setSpacing(12)
        # ★ 倒序展示：新消息插入顶部 → stretch 在顶部
        # 底部不设 stretch，让内容从顶部排列

        self._scroll.setWidget(self._container)
        root.addWidget(self._scroll, 1)

        # Placeholder when empty
        self._placeholder = QLabel("暂无对话，开启监控后自动显示")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setStyleSheet(
            f"color:{S.TEXT_LIGHT}; font-size:13px; padding:30px;"
        )
        self._layout.addWidget(self._placeholder)
        self._layout.addStretch()

    def append_entry(self, session_name: str, user_msg: str, ai_reply: str):
        """
        Append a Q&A entry. Thread-safe: can be called from any thread.
        Uses Qt signal to marshal to the GUI thread.
        """
        self._signal.message_received.emit(session_name, user_msg, ai_reply)

    def append_log_message(self, level: str, message: str):
        """
        Append a log message (status/activity). Thread-safe.
        level: 'info', 'warning', 'error', 'debug'
        """
        self._signal.log_message_received.emit(level, message)

    def _append_entry_gui(self, session_name: str, user_msg: str, ai_reply: str):
        """Actually append to the GUI (runs on main thread via signal)."""
        # Hide placeholder
        if self._placeholder.isVisible():
            self._placeholder.hide()

        entry = self._make_entry_widget(session_name, user_msg, ai_reply)
        # ★ 倒序：新条目插入到顶部（index 0）
        self._layout.insertWidget(0, entry)

        self._entry_count += 1
        self._count_label.setText(f"共 {self._entry_count} 条")

        # Auto-scroll to top (newest messages are at top)
        QTimer.singleShot(50, self._scroll_to_top)

        # Prune old entries if too many
        self._prune_old_entries()

    def _append_log_gui(self, level: str, message: str):
        """Append a log message to the GUI (runs on main thread via signal)."""
        # Hide placeholder
        if self._placeholder.isVisible():
            self._placeholder.hide()

        entry = self._make_log_widget(level, message)
        # ★ 倒序：新日志插入到顶部（index 0）
        self._layout.insertWidget(0, entry)

        # Auto-scroll to top
        QTimer.singleShot(50, self._scroll_to_top)

    def _make_log_widget(self, level: str, message: str) -> QFrame:
        """Create a styled log message widget."""
        frame = QFrame()
        
        # Color based on level
        colors = {
            'info': '#2196F3',
            'warning': '#FF9800', 
            'error': '#F44336',
            'debug': '#9E9E9E',
            'success': '#4CAF50',
        }
        color = colors.get(level.lower(), S.TEXT_LIGHT)
        
        icons = {
            'info': 'ℹ️',
            'warning': '⚠️',
            'error': '❌',
            'debug': '🔍',
            'success': '✅',
        }
        icon = icons.get(level.lower(), '•')
        
        frame.setStyleSheet(
            f"background: transparent; border: none; border-left: 3px solid {color};"
        )
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(6)

        # Icon + message
        time_str = datetime.now().strftime("%H:%M:%S")
        log_label = QLabel(f"{icon} [{time_str}] {message}")
        log_label.setWordWrap(True)
        log_label.setStyleSheet(
            f"font-size:11px; color:{color}; border:none;"
        )
        layout.addWidget(log_label)
        
        return frame

    def _make_entry_widget(self, session_name: str, user_msg: str, ai_reply: str) -> QFrame:
        """Create a styled Q&A entry widget."""
        frame = QFrame()
        frame.setStyleSheet(
            f"background: {S.BG_CARD}; border: 1px solid {S.BORDER};"
            f"border-radius: 8px;"
        )
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(6)

        # Header: contact name + timestamp
        header = QHBoxLayout()
        name_label = QLabel(f"👤 {session_name}")
        name_label.setStyleSheet(
            f"font-size:12px; font-weight:bold; color:{S.PRIMARY}; border:none;"
        )
        header.addWidget(name_label)
        header.addStretch()
        time_str = datetime.now().strftime("%H:%M:%S")
        time_label = QLabel(time_str)
        time_label.setStyleSheet(
            f"font-size:10px; color:{S.TEXT_LIGHT}; border:none;"
        )
        header.addWidget(time_label)
        layout.addLayout(header)

        # User message (question)
        q_bubble = QLabel(user_msg)
        q_bubble.setWordWrap(True)
        q_bubble.setStyleSheet(
            f"background: {S.PRIMARY_LIGHT}; color: {S.TEXT_DARK};"
            f"padding: 8px 12px; border-radius: 6px; font-size: 12px; border: none;"
        )
        q_bubble.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(q_bubble)

        # AI reply (answer)
        a_label = QLabel("🤖 回复:")
        a_label.setStyleSheet(
            f"font-size:11px; color:{S.TEXT_SECONDARY}; border:none; margin-top:2px;"
        )
        layout.addWidget(a_label)

        a_bubble = QLabel(ai_reply)
        a_bubble.setWordWrap(True)
        a_bubble.setStyleSheet(
            f"background: #F0FDF4; color: {S.TEXT_DARK};"
            f"padding: 8px 12px; border-radius: 6px; font-size: 12px; border: none;"
        )
        a_bubble.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(a_bubble)

        return frame

    def _scroll_to_top(self):
        """Scroll to the top of the chat log (newest first)."""
        vbar = self._scroll.verticalScrollBar()
        vbar.setValue(0)

    def _prune_old_entries(self):
        """Remove oldest entries if exceeding max."""
        # Count actual entry widgets
        entries = []
        for i in range(self._layout.count()):
            item = self._layout.itemAt(i)
            w = item.widget() if item else None
            if w and isinstance(w, QFrame):
                entries.append((i, w))

        if len(entries) > self._max_entries:
            # ★ 倒序：最旧的条目（最底部）需要被移除
            to_remove = len(entries) - self._max_entries
            # 从最底部（最后一个）开始移除
            for idx in reversed(range(len(entries) - to_remove, len(entries))):
                layout_idx, widget = entries[idx]
                self._layout.removeWidget(widget)
                widget.deleteLater()

    def _clear_log(self):
        """Clear all chat log entries."""
        while self._layout.count() > 0:
            item = self._layout.takeAt(0)
            w = item.widget()
            if w and w is not self._placeholder:
                w.deleteLater()

        self._layout.addWidget(self._placeholder)
        self._placeholder.show()
        self._layout.addStretch()
        self._entry_count = 0
        self._count_label.setText("")
