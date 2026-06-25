"""
Task list page -- tabbed view with task cards.
Replicates TaskList.vue: tab bar + scrollable card list.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QFrame, QScrollArea, QSizePolicy, QMessageBox,
)
from loguru import logger

from gui import styles as S


class TaskCard(QFrame):
    """Single task card with toggle / edit / delete / execute buttons."""

    edit_clicked = pyqtSignal(dict)
    execute_clicked = pyqtSignal(dict)

    def __init__(self, task: dict, parent=None):
        super().__init__(parent)
        self.setObjectName("taskCard")
        self.setStyleSheet(S.CARD_STYLE)
        self.task = task
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        # Row 1: name + status badge
        row1 = QHBoxLayout()
        name_label = QLabel(self.task.get("name", "未命名"))
        name_label.setStyleSheet(f"font-size:15px; font-weight:bold; color:{S.TEXT_DARK}; border:none;")
        row1.addWidget(name_label)

        status = self.task.get("status", "active")
        badge_text = "运行中" if status == "active" else "已暂停"
        badge_color = S.SUCCESS if status == "active" else S.WARNING
        badge = QLabel(badge_text)
        badge.setStyleSheet(
            f"background:{badge_color}; color:white; padding:2px 10px;"
            f"border-radius:10px; font-size:11px; border:none;"
        )
        badge.setFixedHeight(22)
        row1.addWidget(badge)
        row1.addStretch()
        layout.addLayout(row1)

        # Row 2: type + AI tag
        row2 = QHBoxLayout()
        type_map = {"long_term": "长期任务", "specific": "定时任务", "proactive": "主动任务"}
        type_label = QLabel(type_map.get(self.task.get("type", ""), self.task.get("type", "")))
        type_label.setStyleSheet(f"color:{S.TEXT_SECONDARY}; font-size:12px; border:none;")
        row2.addWidget(type_label)

        if self.task.get("ai_analysis"):
            ai_tag = QLabel("AI 分析")
            ai_tag.setStyleSheet(
                f"background:{S.PRIMARY_LIGHT}; color:{S.PRIMARY};"
                f"padding:2px 8px; border-radius:8px; font-size:11px; border:none;"
            )
            ai_tag.setFixedHeight(20)
            row2.addWidget(ai_tag)

        row2.addStretch()
        layout.addLayout(row2)

        # Row 3: config preview (first 80 chars)
        config = self.task.get("config", {})
        content = config.get("content", config.get("message", ""))
        if content:
            preview = content[:80] + ("..." if len(content) > 80 else "")
            desc = QLabel(preview)
            desc.setStyleSheet(f"color:{S.TEXT_LIGHT}; font-size:12px; border:none;")
            desc.setWordWrap(True)
            layout.addWidget(desc)

        # Row 4: buttons
        row4 = QHBoxLayout()
        row4.addStretch()

        toggle_text = "暂停" if self.task.get("status") == "active" else "启动"
        self.toggle_btn = QPushButton(toggle_text)
        self.toggle_btn.setStyleSheet(S.GHOST_BUTTON)
        row4.addWidget(self.toggle_btn)

        edit_btn = QPushButton("编辑")
        edit_btn.setStyleSheet(S.GHOST_BUTTON)
        edit_btn.clicked.connect(lambda: self.edit_clicked.emit(self.task))
        row4.addWidget(edit_btn)

        exec_btn = QPushButton("执行")
        exec_btn.setStyleSheet(S.SUCCESS_BUTTON)
        exec_btn.clicked.connect(lambda: self.execute_clicked.emit(self.task))
        row4.addWidget(exec_btn)

        self.del_btn = QPushButton("删除")
        self.del_btn.setStyleSheet(S.DANGER_BUTTON)
        row4.addWidget(self.del_btn)

        layout.addLayout(row4)


class TaskListPage(QWidget):
    """
    Task list page with tabs (long_term / specific / proactive)
    and a scrollable list of task cards.
    """

    # Emitted when user clicks "Add task" or "Edit" on a card
    create_task = pyqtSignal(str)       # task_type
    edit_task = pyqtSignal(dict)        # full task dict

    def __init__(self, task_store, bot_ctx: dict, parent=None):
        super().__init__(parent)
        self.task_store = task_store
        self.bot_ctx = bot_ctx
        self._current_tab = "long_term"
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 12)
        root.setSpacing(12)

        # Header row
        header = QHBoxLayout()
        title = QLabel("任务管理")
        title.setStyleSheet(f"font-size:20px; font-weight:bold; color:{S.TEXT_DARK};")
        header.addWidget(title)
        header.addStretch()

        add_btn = QPushButton("+ 新建任务")
        add_btn.setStyleSheet(S.PRIMARY_BUTTON)
        add_btn.clicked.connect(lambda: self.create_task.emit(self._current_tab))
        header.addWidget(add_btn)
        root.addLayout(header)

        # Tab bar
        tab_row = QHBoxLayout()
        tab_row.setSpacing(0)
        self._tabs = {}
        for key, label in [("long_term", "长期任务"), ("specific", "定时任务"), ("proactive", "主动任务")]:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setStyleSheet(S.TAB_STYLE)
            btn.clicked.connect(lambda checked, k=key: self._switch_tab(k))
            tab_row.addWidget(btn)
            self._tabs[key] = btn
        tab_row.addStretch()
        root.addLayout(tab_row)

        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {S.BORDER};")
        sep.setFixedHeight(1)
        root.addWidget(sep)

        # Scroll area for cards
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet(S.SCROLL_AREA_STYLE)

        self._card_container = QWidget()
        self._card_container.setStyleSheet(f"background:{S.BG_MAIN};")
        self._card_layout = QVBoxLayout(self._card_container)
        self._card_layout.setContentsMargins(0, 4, 0, 4)
        self._card_layout.setSpacing(12)
        self._card_layout.addStretch()

        self._scroll.setWidget(self._card_container)
        root.addWidget(self._scroll, 1)

        # Default tab
        self._tabs["long_term"].setChecked(True)

    def _switch_tab(self, key: str):
        self._current_tab = key
        for k, btn in self._tabs.items():
            btn.setChecked(k == key)
        self.refresh()

    def refresh(self):
        """Reload task cards from the store."""
        # Clear existing cards
        while self._card_layout.count() > 1:
            item = self._card_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        tasks = self.task_store.list_tasks(self._current_tab)

        if not tasks:
            empty = QLabel("暂无任务，点击右上角新建")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet(f"color:{S.TEXT_LIGHT}; font-size:14px; padding:40px;")
            self._card_layout.insertWidget(0, empty)
        else:
            for i, task in enumerate(tasks):
                card = TaskCard(task)
                card.toggle_btn.clicked.connect(lambda checked, tid=task["id"]: self._toggle(tid))
                card.del_btn.clicked.connect(lambda checked, tid=task["id"], name=task["name"]: self._delete(tid, name))
                card.edit_clicked.connect(self.edit_task.emit)
                card.execute_clicked.connect(self._execute_task)
                self._card_layout.insertWidget(i, card)

    def _toggle(self, task_id: str):
        self.task_store.toggle_task(task_id)
        self.refresh()

    def _delete(self, task_id: str, name: str):
        reply = QMessageBox.question(
            self, "确认删除",
            f"确定要删除任务「{name}」吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.task_store.delete_task(task_id)
            self.refresh()

    def _execute_task(self, task: dict):
        """Immediately execute a task (send message now)."""
        scheduler = self.bot_ctx.get("task_scheduler")
        if not scheduler:
            QMessageBox.warning(self, "提示", "调度器未启动，无法执行任务")
            return

        config = task.get("config", {})
        contacts = config.get("contacts", [])
        message = config.get("message", config.get("content", ""))

        if not contacts or not message:
            QMessageBox.warning(self, "提示", "任务缺少联系人或消息内容")
            return

        reply = QMessageBox.question(
            self, "确认执行",
            f"立即执行任务「{task['name']}」？\n将发送给: {', '.join(contacts[:5])}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                scheduler.add_send_task(
                    name=f"[手动] {task['name']}",
                    contacts=contacts,
                    message=message,
                    once="now",
                    rewrite=task.get("ai_analysis", False),
                )
                QMessageBox.information(self, "成功", "任务已提交执行")
            except Exception as e:
                logger.error("手动执行任务失败: {}", e)
                QMessageBox.critical(self, "错误", f"执行失败: {e}")
