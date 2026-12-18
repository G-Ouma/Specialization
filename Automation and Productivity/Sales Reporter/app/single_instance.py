"""Keep one copy of the app running.

The app can start at sign-in (in the tray) and again from the Start menu. Two copies would both
send the daily report, so a second copy asks the first to show its window, then exits.
"""
import getpass
import re

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

WAKE_MESSAGE = b"show"
TIMEOUT_MS = 1000


def default_server_name():
    # One copy per Windows user: two people signed in to the same PC each get their own app.
    user = re.sub(r"[^A-Za-z0-9_-]", "_", getpass.getuser() or "user")
    return f"SalesReporter-{user}"


class SingleInstance(QObject):
    """Call claim() at start-up. If it returns False another copy is running and has been asked to show itself."""

    show_requested = Signal()

    def __init__(self, name=None, parent=None):
        super().__init__(parent)
        self.name = name or default_server_name()
        self.server = None

    def claim(self):
        if self.wake_other_copy():
            return False
        # A copy that crashed can leave its socket file behind (on macOS/Linux); clear it before listening.
        QLocalServer.removeServer(self.name)
        self.server = QLocalServer(self)
        self.server.newConnection.connect(self.accept)
        self.server.listen(self.name)
        return True

    def wake_other_copy(self):
        socket = QLocalSocket()
        socket.connectToServer(self.name)
        if not socket.waitForConnected(TIMEOUT_MS):
            return False
        socket.write(WAKE_MESSAGE)
        socket.waitForBytesWritten(TIMEOUT_MS)
        socket.disconnectFromServer()
        return True

    def accept(self):
        while self.server.hasPendingConnections():
            connection = self.server.nextPendingConnection()
            connection.readyRead.connect(lambda c=connection: self.read(c))
            connection.disconnected.connect(connection.deleteLater)
            if connection.bytesAvailable():
                self.read(connection)

    def read(self, connection):
        if WAKE_MESSAGE in bytes(connection.readAll()):
            self.show_requested.emit()

    def release(self):
        if self.server is not None:
            self.server.close()
            self.server = None
