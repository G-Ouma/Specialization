"""The system-tray icon that keeps the app running in the background for the daily report."""
from PySide6.QtCore import Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from app.theme import ASSETS

APP_ICON_PATH = ASSETS / "app-icon.svg"


def app_icon():
    return QIcon(str(APP_ICON_PATH))


class TrayIcon(QSystemTrayIcon):
    """Right-click menu: Open, Send Report Now, Quit. A click on the icon opens the window."""

    open_requested = Signal()
    send_requested = Signal()
    quit_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(app_icon(), parent)
        self.setToolTip("Daily Sales Reporter")

        self.menu = QMenu()
        self.open_action = QAction("Open Sales Reporter", self.menu)
        self.open_action.triggered.connect(self.open_requested)
        self.send_action = QAction("Send Report Now", self.menu)
        self.send_action.triggered.connect(self.send_requested)
        self.quit_action = QAction("Quit", self.menu)
        self.quit_action.triggered.connect(self.quit_requested)
        self.menu.addAction(self.open_action)
        self.menu.addAction(self.send_action)
        self.menu.addSeparator()
        self.menu.addAction(self.quit_action)
        self.setContextMenu(self.menu)

        self.activated.connect(self.on_activated)

    def on_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.open_requested.emit()

    def set_status(self, text):
        self.setToolTip(f"Daily Sales Reporter\n{text}")

    def notify(self, title, message, error=False):
        icon = QSystemTrayIcon.MessageIcon.Warning if error else QSystemTrayIcon.MessageIcon.Information
        self.showMessage(title, message, icon, 8000)
