from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QListWidget, QListWidgetItem

from app import todos
from app.background import BackgroundTask
from app.errors import friendly_error
from app.report_job import send_todo_reminder
from app.theme import page_heading, set_tone


class TodoPage(QWidget):
    """The morning to-do list: add tasks, tick them off, and email the open ones."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.send_task = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 25, 30, 25)
        layout.setSpacing(15)
        layout.addWidget(page_heading("To-do List"))
        intro = QLabel("Jot down what needs doing. Open tasks can be emailed each morning with, or instead of, the sales report (choose on the Email Settings page).")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        add_row = QHBoxLayout()
        self.task_input = QLineEdit()
        self.task_input.setPlaceholderText("For example: Order 10 bales of sugar")
        self.task_input.setMaxLength(todos.MAX_LENGTH)
        self.task_input.returnPressed.connect(self.add_task)
        add_row.addWidget(self.task_input, 1)
        self.add_button = QPushButton("Add Task")
        self.add_button.clicked.connect(self.add_task)
        add_row.addWidget(self.add_button)
        layout.addLayout(add_row)

        self.task_list = QListWidget()
        self.task_list.setObjectName("todoList")
        self.task_list.itemChanged.connect(self.task_ticked)
        layout.addWidget(self.task_list, 1)

        buttons = QHBoxLayout()
        self.delete_button = QPushButton("Delete Selected")
        self.delete_button.clicked.connect(self.delete_selected)
        self.clear_button = QPushButton("Clear Completed")
        self.clear_button.clicked.connect(self.clear_completed)
        self.send_button = QPushButton("Email To-do List Now")
        self.send_button.clicked.connect(self.send_now)
        for button in (self.delete_button, self.clear_button, self.send_button):
            buttons.addWidget(button)
        buttons.addStretch()
        layout.addLayout(buttons)

        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        self.refresh()

    def refresh(self):
        self.task_list.blockSignals(True)
        self.task_list.clear()
        for todo in todos.list_todos():
            item = QListWidgetItem(todo["text"])
            item.setData(Qt.ItemDataRole.UserRole, todo["id"])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if todo["done"] else Qt.CheckState.Unchecked)
            font = item.font()
            font.setStrikeOut(todo["done"])
            item.setFont(font)
            self.task_list.addItem(item)
        self.task_list.blockSignals(False)
        open_count = sum(1 for todo in todos.list_todos(include_done=False))
        self.clear_button.setEnabled(self.task_list.count() > open_count)

    def show_status(self, text, tone=""):
        set_tone(self.status, tone)
        self.status.setText(text)

    def add_task(self):
        try:
            todos.add_todo(self.task_input.text())
        except ValueError as error:
            self.show_status(str(error), "error")
            return
        except Exception as error:
            self.show_status(friendly_error(error, "save the task"), "error")
            return
        self.task_input.clear()
        self.show_status("")
        self.refresh()

    def task_ticked(self, item):
        todos.set_done(item.data(Qt.ItemDataRole.UserRole), item.checkState() == Qt.CheckState.Checked)
        self.refresh()

    def delete_selected(self):
        item = self.task_list.currentItem()
        if item is None:
            self.show_status("Click a task first, then Delete Selected.")
            return
        todos.delete_todo(item.data(Qt.ItemDataRole.UserRole))
        self.refresh()

    def clear_completed(self):
        removed = todos.clear_done()
        self.show_status(f"Removed {removed} completed task{'s' if removed != 1 else ''}.")
        self.refresh()

    def send_now(self):
        self.send_button.setEnabled(False)
        self.show_status("Sending your to-do list...")
        self.send_task = BackgroundTask(send_todo_reminder, parent=self)
        self.send_task.succeeded.connect(self.sent)
        self.send_task.failed.connect(lambda error: self.show_status(f"To-do list not sent. {error}", "error"))
        self.send_task.finished.connect(lambda: self.send_button.setEnabled(True))
        self.send_task.start()

    def sent(self, recipients):
        if recipients:
            self.show_status(f"To-do list sent to {', '.join(recipients)}.", "success")
        else:
            self.show_status("Nothing to send: there are no open tasks.")
