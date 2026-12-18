from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton

from app.licence import LicenceError, TRIAL_DAYS, activate, licence_status
from app.support import contact_lines
from app.theme import page_heading, set_tone

# Shown to people who need a key. Change it to say how customers pay you (M-Pesa till, phone, email).
HOW_TO_BUY = (
    f"Every new copy includes a {TRIAL_DAYS}-day free trial. To keep sending reports afterwards, "
    "buy a licence and you'll receive a key by email or SMS. Paste it below and click Activate."
)


class LicencePage(QWidget):
    """Trial status, and where to paste a licence key."""

    licence_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 25, 30, 25)
        layout.setSpacing(15)
        layout.addWidget(page_heading("Licence"))

        self.status_label = QLabel()
        self.status_label.setObjectName("sectionHeading")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        how_to_buy = QLabel(HOW_TO_BUY)
        how_to_buy.setWordWrap(True)
        layout.addWidget(how_to_buy)
        self.contact_label = QLabel("To buy: " + " · ".join(contact_lines()))
        self.contact_label.setWordWrap(True)
        layout.addWidget(self.contact_label)

        layout.addWidget(QLabel("Licence key"))
        self.key_input = QPlainTextEdit()
        self.key_input.setPlaceholderText("SR1-...")
        self.key_input.setFixedHeight(80)
        layout.addWidget(self.key_input)

        buttons = QHBoxLayout()
        self.activate_button = QPushButton("Activate")
        self.activate_button.clicked.connect(self.activate_key)
        buttons.addWidget(self.activate_button)
        buttons.addStretch()
        layout.addLayout(buttons)

        self.message = QLabel()
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        layout.addStretch()

        self.refresh()

    def refresh(self):
        status = licence_status()
        self.status_label.setText(status.describe())
        return status

    def activate_key(self):
        try:
            status = activate(self.key_input.toPlainText())
        except LicenceError as error:
            set_tone(self.message, "error")
            self.message.setText(str(error))
            return
        except Exception as error:
            set_tone(self.message, "error")
            self.message.setText(f"The key couldn't be saved: {error}")
            return
        self.key_input.clear()
        set_tone(self.message, "success")
        self.message.setText("Thank you! Your licence is active.")
        self.status_label.setText(status.describe())
        self.licence_changed.emit()
