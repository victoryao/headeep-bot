"""Launch HeadeepBot GUI standalone (for testing/preview)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import yaml
from PyQt6.QtWidgets import QApplication
from core.task_store import TaskStore
from task.auto_reply import AutoReplyTask
from gui.main_window import MainWindow

# Load config from settings.yaml
config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config", "settings.yaml")
config = {}
if os.path.exists(config_path):
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}
    print(f"[OK] Config loaded: {config_path}")
else:
    print(f"[WARN] Config not found: {config_path}, using defaults")

# Create dependencies
task_store = TaskStore("data/tasks.db")
mock_task = AutoReplyTask(None, None, None, None, None, {})

bot_ctx = {
    "wechat": None,
    "client": None,
    "task_scheduler": None,
    "task_store": task_store,
    "auto_reply_task": mock_task,
    "config": config,
}

app = QApplication(sys.argv)
window = MainWindow(bot_ctx)
window.show()
print("[OK] HeadeepBot GUI launched")
print("[OK] Please login to continue")

sys.exit(app.exec())
