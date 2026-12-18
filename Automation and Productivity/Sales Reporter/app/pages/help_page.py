from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton

from app import config, logs
from app.licence import licence_status
from app.support import APP_PASSWORD_TROUBLE, WEBSITE, app_password_steps_html, contact_lines
from app.theme import ACCENT, page_heading
from app.version import __version__

QUICK_START = [
    "<b>Business Settings:</b> your business name and currency. Run the setup wizard from here at any time.",
    "<b>Sales Data:</b> choose your sales file (CSV or Excel) and tell the app which column is which.",
    "<b>Email Settings:</b> your Gmail address, App Password and who gets the report. Click Test Connection.",
    "<b>Daily email:</b> on Email Settings, tick the morning email, pick a time and what to send.",
    "<b>Dashboard:</b> see today's figures, charts and low stock. Click Send Report Now to email them straight away.",
]


def section(text):
    label = QLabel(text)
    label.setObjectName("sectionHeading")
    return label


def paragraph(text):
    label = QLabel(text)
    label.setWordWrap(True)
    return label


class HelpPage(QWidget):
    """Version, how to get help, a short how-to, and the folders support may ask for."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 25, 30, 25)
        layout.setSpacing(12)
        layout.addWidget(page_heading("Help"))

        layout.addWidget(section("About"))
        self.about_label = paragraph("")
        layout.addWidget(self.about_label)

        layout.addWidget(section("Getting help"))
        self.contact_label = paragraph("<br>".join(contact_lines()))
        layout.addWidget(self.contact_label)
        layout.addWidget(paragraph("If something goes wrong, the log file helps whoever supports you see what happened."))
        buttons = QHBoxLayout()
        self.log_button = QPushButton("Open Log Folder")
        self.log_button.clicked.connect(self.open_log_folder)
        buttons.addWidget(self.log_button)
        self.data_button = QPushButton("Open Data Folder")
        self.data_button.setToolTip("Your settings, report history and to-do list. Copy this folder to back them up.")
        self.data_button.clicked.connect(self.open_data_folder)
        buttons.addWidget(self.data_button)
        self.website_button = QPushButton("Visit Website")
        self.website_button.clicked.connect(self.open_website)
        buttons.addWidget(self.website_button)
        buttons.addStretch()
        layout.addLayout(buttons)

        layout.addWidget(section("Quick start"))
        layout.addWidget(paragraph("<ol style='margin-left:-20px'>" + "".join(f"<li>{step}</li>" for step in QUICK_START) + "</ol>"))

        self.app_password_section = section("Gmail App Password, step by step")
        layout.addWidget(self.app_password_section)
        layout.addWidget(paragraph("Gmail doesn't let apps use your normal password. It gives each app its own password instead:"))
        steps = paragraph(app_password_steps_html(ACCENT))
        steps.setOpenExternalLinks(True)
        layout.addWidget(steps)
        trouble = paragraph(APP_PASSWORD_TROUBLE.replace("<a href=", f"<a style='color: {ACCENT};' href="))
        trouble.setObjectName("metricTitle")
        trouble.setOpenExternalLinks(True)
        layout.addWidget(trouble)
        layout.addStretch()
        self.refresh()

    def refresh(self):
        self.about_label.setText(
            f"Daily Sales Reporter, version {__version__}. Made in Kenya for shops and small distributors.<br>"
            f"Licence: {licence_status().describe()}"
        )

    @staticmethod
    def open_folder(path):
        path.mkdir(parents=True, exist_ok=True)
        return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def open_log_folder(self):
        return self.open_folder(logs.LOG_DIR)

    def open_data_folder(self):
        return self.open_folder(config.DATA_DIR)

    def open_website(self):
        return QDesktopServices.openUrl(QUrl(WEBSITE))
