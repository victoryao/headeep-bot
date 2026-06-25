"""
Task form page -- create or edit a task.
Replicates LongTermTask.vue and SpecificTask.vue forms.
"""
from __future__ import annotations

import json
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QLineEdit, QTextEdit, QCheckBox, QComboBox, QFrame,
    QScrollArea, QSizePolicy, QMessageBox, QInputDialog,
    QDateTimeEdit, QRadioButton, QButtonGroup, QGroupBox,
)
from PyQt6.QtCore import QDateTime
from loguru import logger

from gui import styles as S


# ── Template snippets ─────────────────────────────────
LONG_TERM_TEMPLATES = [
    ("客户维护", "定期问候老客户，保持关系 warmth"),
    ("产品推荐", "根据客户兴趣推荐新品或促销活动"),
    ("节日问候", "在节日时发送祝福消息给重要客户"),
]

SPECIFIC_TEMPLATES = [
    ("早安问候", "早上好呀~今天也要开心哦！"),
    ("活动通知", "亲，我们店铺最近有活动，优惠力度很大哦~"),
    ("售后关怀", "亲，上次买的东西用得还好吗？有什么问题随时找我~"),
]


class TaskFormPage(QWidget):
    """
    Task create/edit form.
    Switches between long_term and specific task layouts.
    """

    # Emitted when user saves or cancels
    go_back = pyqtSignal()

    def __init__(self, task_store, parent=None):
        super().__init__(parent)
        self.task_store = task_store
        self._editing_task: dict | None = None
        self._task_type: str = "long_term"
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 12)
        root.setSpacing(16)

        # Header
        header = QHBoxLayout()
        self._back_btn = QPushButton("← 返回")
        self._back_btn.setStyleSheet(S.GHOST_BUTTON)
        self._back_btn.clicked.connect(self.go_back.emit)
        header.addWidget(self._back_btn)

        self._title_label = QLabel("新建任务")
        self._title_label.setStyleSheet(f"font-size:18px; font-weight:bold; color:{S.TEXT_DARK};")
        header.addWidget(self._title_label)
        header.addStretch()
        root.addLayout(header)

        # Scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(S.SCROLL_AREA_STYLE)

        form_widget = QWidget()
        form_widget.setStyleSheet(f"background:{S.BG_MAIN};")
        self._form = QVBoxLayout(form_widget)
        self._form.setContentsMargins(0, 0, 8, 0)
        self._form.setSpacing(16)

        # ── Name field ────────────────────────────────
        self._form.addWidget(self._make_label("任务名称"))
        self._name_input = QLineEdit()
        self._name_input.setPlaceholderText("给任务取个名字")
        self._name_input.setStyleSheet(S.INPUT_STYLE)
        self._name_input.setFixedHeight(40)
        self._form.addWidget(self._name_input)

        # ── AI analysis toggle ────────────────────────
        self._ai_check = QCheckBox("启用 AI 智能分析（根据对话上下文智能回复）")
        self._ai_check.setStyleSheet(S.CHECKBOX_STYLE)
        self._form.addWidget(self._ai_check)

        # ── Content area (long_term) ──────────────────
        self._content_label = self._make_label("任务内容 / 指令")
        self._form.addWidget(self._content_label)

        self._content_input = QTextEdit()
        self._content_input.setPlaceholderText("描述你希望 bot 执行的任务...")
        self._content_input.setStyleSheet(S.INPUT_STYLE)
        self._content_input.setMinimumHeight(120)
        self._form.addWidget(self._content_input)

        # Template picker (long_term)
        self._template_row = QHBoxLayout()
        self._template_btn = QPushButton("📋 使用模板")
        self._template_btn.setStyleSheet(S.GHOST_BUTTON)
        self._template_btn.clicked.connect(self._pick_template)
        self._template_row.addWidget(self._template_btn)
        self._template_row.addStretch()
        self._form.addLayout(self._template_row)

        # ── Schedule config (specific tasks) ──────────
        self._schedule_group = QGroupBox("执行计划")
        self._schedule_group.setStyleSheet(
            f"QGroupBox {{ font-size:13px; font-weight:bold; color:{S.TEXT_DARK};"
            f"border:1px solid {S.BORDER}; border-radius:8px; margin-top:12px; padding-top:16px; }}"
            f"QGroupBox::title {{ subcontrol-origin:margin; left:12px; padding:0 6px; }}"
        )
        sched_layout = QVBoxLayout(self._schedule_group)

        # Cron / Once radio
        radio_row = QHBoxLayout()
        self._sched_group = QButtonGroup()
        self._cron_radio = QRadioButton("周期执行 (Cron)")
        self._once_radio = QRadioButton("一次性执行")
        self._cron_radio.setChecked(True)
        self._sched_group.addButton(self._cron_radio, 0)
        self._sched_group.addButton(self._once_radio, 1)
        radio_row.addWidget(self._cron_radio)
        radio_row.addWidget(self._once_radio)
        radio_row.addStretch()
        sched_layout.addLayout(radio_row)

        # Cron expression
        self._cron_row = QHBoxLayout()
        self._cron_label = QLabel("Cron:")
        self._cron_row.addWidget(self._cron_label)
        self._cron_input = QLineEdit()
        self._cron_input.setPlaceholderText("0 8 * * *  (每天8点)")
        self._cron_input.setStyleSheet(S.INPUT_STYLE)
        self._cron_row.addWidget(self._cron_input)
        sched_layout.addLayout(self._cron_row)

        # Once datetime
        self._once_row = QHBoxLayout()
        self._once_label = QLabel("时间:")
        self._once_row.addWidget(self._once_label)
        self._once_dt = QDateTimeEdit()
        self._once_dt.setCalendarPopup(True)
        self._once_dt.setDateTime(QDateTime.currentDateTime())
        self._once_dt.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        self._once_dt.setStyleSheet(S.INPUT_STYLE)
        self._once_row.addWidget(self._once_dt)
        sched_layout.addLayout(self._once_row)

        # Toggle visibility
        self._cron_radio.toggled.connect(self._on_schedule_toggle)
        self._form.addWidget(self._schedule_group)

        # ── Contacts (specific tasks) ─────────────────
        self._contacts_label = self._make_label("发送对象（每行一个联系人名）")
        self._form.addWidget(self._contacts_label)

        self._contacts_input = QTextEdit()
        self._contacts_input.setPlaceholderText("张三\n李四\n王五")
        self._contacts_input.setStyleSheet(S.INPUT_STYLE)
        self._contacts_input.setMaximumHeight(100)
        self._form.addWidget(self._contacts_input)

        # ── Save button ───────────────────────────────
        btn_row = QHBoxLayout()
        save_btn = QPushButton("保存任务")
        save_btn.setStyleSheet(S.PRIMARY_BUTTON)
        save_btn.setFixedHeight(42)
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(save_btn)
        btn_row.addStretch()

        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet(S.GHOST_BUTTON)
        cancel_btn.setFixedHeight(42)
        cancel_btn.clicked.connect(self.go_back.emit)
        btn_row.addWidget(cancel_btn)

        self._form.addLayout(btn_row)
        self._form.addStretch()

        scroll.setWidget(form_widget)
        root.addWidget(scroll, 1)

    @staticmethod
    def _make_label(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(S.LABEL_STYLE)
        return lbl

    # ── Public API ────────────────────────────────────

    def setup_for_create(self, task_type: str):
        """Configure form for creating a new task."""
        self._editing_task = None
        self._task_type = task_type
        self._title_label.setText(f"新建{'长期' if task_type == 'long_term' else '定时'}任务")
        self._name_input.clear()
        self._ai_check.setChecked(False)
        self._content_input.clear()
        self._cron_input.clear()
        self._contacts_input.clear()
        self._cron_radio.setChecked(True)
        self._once_dt.setDateTime(QDateTime.currentDateTime())
        self._apply_type_visibility()

    def setup_for_edit(self, task: dict):
        """Configure form for editing an existing task."""
        self._editing_task = task
        self._task_type = task.get("type", "long_term")
        self._title_label.setText(f"编辑任务: {task.get('name', '')}")

        config = task.get("config", {})
        self._name_input.setText(task.get("name", ""))
        self._ai_check.setChecked(task.get("ai_analysis", False))
        self._content_input.setPlainText(config.get("content", config.get("message", "")))

        # Schedule
        if config.get("cron"):
            self._cron_radio.setChecked(True)
            self._cron_input.setText(config["cron"])
        elif config.get("once"):
            self._once_radio.setChecked(True)
            try:
                dt = QDateTime.fromString(config["once"], "yyyy-MM-dd HH:mm:ss")
                if dt.isValid():
                    self._once_dt.setDateTime(dt)
            except Exception:
                pass

        # Contacts
        contacts = config.get("contacts", [])
        self._contacts_input.setPlainText("\n".join(contacts))

        self._apply_type_visibility()

    # ── Internal ──────────────────────────────────────

    def _apply_type_visibility(self):
        """Show/hide fields based on task type."""
        is_long_term = self._task_type == "long_term"

        # Long-term: no schedule, no contacts
        self._schedule_group.setVisible(not is_long_term)
        self._contacts_label.setVisible(not is_long_term)
        self._contacts_input.setVisible(not is_long_term)
        self._template_btn.setVisible(is_long_term)  # template button

        if is_long_term:
            self._content_label.setText("任务内容 / 指令")
            self._content_input.setPlaceholderText("描述你希望 bot 执行的任务...")
        else:
            self._content_label.setText("消息内容")
            self._content_input.setPlaceholderText("要发送的消息文本...")

        self._on_schedule_toggle(self._cron_radio.isChecked())

    def _on_schedule_toggle(self, is_cron: bool):
        self._cron_input.setVisible(is_cron)
        self._cron_label.setVisible(is_cron)
        self._once_dt.setVisible(not is_cron)
        self._once_label.setVisible(not is_cron)

    def _pick_template(self):
        templates = LONG_TERM_TEMPLATES if self._task_type == "long_term" else SPECIFIC_TEMPLATES
        names = [t[0] for t in templates]
        name, ok = QInputDialog.getItem(self, "选择模板", "选择一个模板:", names, 0, False)
        if ok and name:
            for t_name, t_content in templates:
                if t_name == name:
                    self._content_input.setPlainText(t_content)
                    break

    def _save(self):
        name = self._name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "提示", "请输入任务名称")
            return

        content = self._content_input.toPlainText().strip()
        if not content:
            QMessageBox.warning(self, "提示", "请输入任务内容")
            return

        config = {"content": content}
        ai_analysis = self._ai_check.isChecked()

        # Specific task extra config
        if self._task_type != "long_term":
            contacts_text = self._contacts_input.toPlainText().strip()
            contacts = [c.strip() for c in contacts_text.splitlines() if c.strip()]
            if not contacts:
                QMessageBox.warning(self, "提示", "请输入至少一个发送对象")
                return
            config["contacts"] = contacts
            config["message"] = content

            if self._cron_radio.isChecked():
                cron = self._cron_input.text().strip()
                if not cron:
                    QMessageBox.warning(self, "提示", "请输入 Cron 表达式")
                    return
                config["cron"] = cron
            else:
                once = self._once_dt.dateTime().toString("yyyy-MM-dd HH:mm:ss")
                config["once"] = once

        try:
            if self._editing_task:
                self.task_store.update_task(
                    self._editing_task["id"],
                    name=name,
                    config=config,
                    ai_analysis=ai_analysis,
                )
                logger.info("GUI 更新任务: {}", name)
            else:
                self.task_store.create_task(
                    name=name,
                    task_type=self._task_type,
                    config=config,
                    ai_analysis=ai_analysis,
                )
                logger.info("GUI 创建任务: {}", name)

            QMessageBox.information(self, "成功", "任务已保存")
            self.go_back.emit()
        except Exception as e:
            logger.error("保存任务失败: {}", e)
            QMessageBox.critical(self, "错误", f"保存失败: {e}")
