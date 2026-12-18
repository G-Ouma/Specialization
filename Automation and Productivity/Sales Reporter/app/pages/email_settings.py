from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit, QComboBox, QSpinBox, QPushButton, QCheckBox

from app.background import BackgroundTask
from app.config import load_config, save_config, is_valid_email, parse_recipients, default_sender_name, SENDER_NAME_MAX
from app.credentials import save_password, get_password
from app.errors import friendly_error
from app.email_service import test_smtp_connection, describe_email_error
from app.report_job import find_app_password, smtp_login_name
from app.daily_job import BOTH, CONTENTS, REPORT
from app.scheduler import SCHEDULE_PERIODS, SCHEDULE_TIMES, describe_next_send
from app.reporting import date_column_warning
from app.support import APP_PASSWORD_PAGE as APP_PASSWORD_HELP
from app.theme import ACCENT, page_heading, set_tone

DEFAULT_PORTS = {"STARTTLS": 587, "SSL": 465}


def validate_email_settings(settings):
    errors = []
    if not is_valid_email(settings["sender_email"]):
        errors.append("Enter a valid sender email.")

    recipients = parse_recipients(settings["recipient_email"])
    if not recipients:
        errors.append("Enter at least one recipient email.")
    else:
        invalid = [email for email in recipients if not is_valid_email(email)]
        if invalid:
            errors.append(f"Not a valid email: {', '.join(invalid)}.")

    if not settings["smtp_host"]:
        errors.append("Enter the SMTP host, for example smtp.gmail.com.")

    return errors


class EmailSettingsPage(QWidget):
    settings_saved = Signal()
    app_password_help_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.test_task = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 25, 30, 25)
        layout.setSpacing(15)

        layout.addWidget(page_heading("Email Settings"))
        layout.addWidget(QLabel("Choose who sends and receives the daily report, and how to reach your mail server."))

        form = QFormLayout()
        form.setSpacing(10)

        self.sender_input = QLineEdit()
        self.sender_input.setPlaceholderText("you@gmail.com")
        form.addRow("Sender email", self.sender_input)

        self.sender_name_input = QLineEdit()
        self.sender_name_input.setMaxLength(SENDER_NAME_MAX)
        self.sender_name_input.setToolTip("The name recipients see in their inbox. Leave blank to use your business name followed by \"Reports\".")
        form.addRow("Sender name", self.sender_name_input)

        self.recipient_input = QLineEdit()
        self.recipient_input.setPlaceholderText("owner@example.com, manager@example.com")
        form.addRow("Recipient email(s)", self.recipient_input)

        self.host_input = QLineEdit()
        self.host_input.setPlaceholderText("smtp.gmail.com")
        form.addRow("SMTP host", self.host_input)

        self.port_input = QSpinBox()
        self.port_input.setRange(1, 65535)
        form.addRow("SMTP port", self.port_input)

        self.security_input = QComboBox()
        self.security_input.addItems(["STARTTLS", "SSL"])
        self.security_input.currentTextChanged.connect(self.update_default_port)
        form.addRow("Security", self.security_input)

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Leave blank to log in with the sender email")
        form.addRow("SMTP username", self.username_input)

        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("App password", self.password_input)

        layout.addLayout(form)

        help_label = QLabel(
            "For Gmail, turn on 2-Step Verification and create an "
            f"<a href='{APP_PASSWORD_HELP}' style='color: {ACCENT};'>App Password</a>. "
            "The password is kept in your computer's credential store, never in a file."
        )
        help_label.setOpenExternalLinks(True)
        help_label.setWordWrap(True)
        layout.addWidget(help_label)
        self.app_password_guide_button = QPushButton("How do I get an App Password? Step-by-step guide")
        self.app_password_guide_button.setObjectName("linkButton")
        self.app_password_guide_button.setFlat(True)
        self.app_password_guide_button.clicked.connect(self.app_password_help_requested)
        layout.addWidget(self.app_password_guide_button, 0, Qt.AlignmentFlag.AlignLeft)

        layout.addWidget(self.create_schedule_section())

        buttons = QHBoxLayout()
        self.save_button = QPushButton("Save Email Settings")
        self.save_button.clicked.connect(self.save_settings)
        self.test_button = QPushButton("Test Connection")
        self.test_button.clicked.connect(self.test_connection)
        buttons.addWidget(self.save_button)
        buttons.addWidget(self.test_button)
        buttons.addStretch()
        layout.addLayout(buttons)

        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        layout.addStretch()

        self.load_settings()

    def create_schedule_section(self):
        section = QWidget()
        section_layout = QVBoxLayout(section)
        section_layout.setContentsMargins(0, 10, 0, 0)
        heading = QLabel("Daily report")
        heading.setObjectName("sectionHeading")
        section_layout.addWidget(heading)

        self.schedule_enabled_input = QCheckBox("Send a morning email automatically every day")
        self.schedule_enabled_input.toggled.connect(self.update_schedule_controls)
        section_layout.addWidget(self.schedule_enabled_input)

        form = QFormLayout()
        form.setSpacing(10)
        self.daily_contents_input = QComboBox()
        for key, label in CONTENTS.items():
            self.daily_contents_input.addItem(label, key)
        self.daily_contents_input.setToolTip("What goes out each morning: the sales report, your open to-do list (To-do List page), or both.")
        self.daily_contents_input.currentIndexChanged.connect(self.contents_changed)
        form.addRow("Send", self.daily_contents_input)
        self.daily_combine_input = QComboBox()
        self.daily_combine_input.addItem("One email", True)
        self.daily_combine_input.addItem("Two separate emails", False)
        form.addRow("Send both as", self.daily_combine_input)
        self.schedule_time_input = QComboBox()
        self.schedule_time_input.addItems(SCHEDULE_TIMES)
        form.addRow("Send at", self.schedule_time_input)
        self.schedule_period_input = QComboBox()
        self.schedule_period_input.addItems(SCHEDULE_PERIODS)
        self.schedule_period_input.setToolTip("Which sales to include. Needs a date column (Sales Data page); without one the report covers the whole file.")
        form.addRow("Report on", self.schedule_period_input)
        self.schedule_period_input.currentTextChanged.connect(self.contents_changed)
        section_layout.addLayout(form)

        self.date_warning = QLabel()
        self.date_warning.setWordWrap(True)
        set_tone(self.date_warning, "error")
        self.date_warning.hide()
        section_layout.addWidget(self.date_warning)

        note = QLabel(
            "The app sends the report while it is open or sitting in the system tray. Closing the window "
            "keeps it in the tray; right-click the tray icon and choose Quit to stop it. If the computer "
            "was off at the chosen time, the report goes out as soon as the app is running again."
        )
        note.setWordWrap(True)
        note.setObjectName("metricTitle")
        section_layout.addWidget(note)

        self.schedule_status = QLabel()
        section_layout.addWidget(self.schedule_status)
        return section

    def contents_changed(self, _index):
        self.update_schedule_controls()

    def update_schedule_controls(self, enabled=None):
        enabled = self.schedule_enabled_input.isChecked() if enabled is None else enabled
        contents = self.daily_contents_input.currentData()
        self.daily_contents_input.setEnabled(enabled)
        self.schedule_time_input.setEnabled(enabled)
        self.schedule_period_input.setEnabled(enabled and contents != "todo")
        self.daily_combine_input.setEnabled(enabled and contents == BOTH)
        self.refresh_date_warning(enabled)

    def refresh_date_warning(self, enabled=None):
        """Point out that the scheduled period can't be honoured without a date column."""
        enabled = self.schedule_enabled_input.isChecked() if enabled is None else enabled
        warning = ""
        if enabled and self.daily_contents_input.currentData() != "todo":
            warning = date_column_warning(load_config(), self.schedule_period_input.currentText())
        self.date_warning.setText(warning)
        self.date_warning.setVisible(bool(warning))

    def show_schedule_status(self, config, now=None):
        self.schedule_status.setText(describe_next_send(config, now or datetime.now()))

    def load_settings(self):
        config = load_config()
        self.schedule_enabled_input.setChecked(bool(config.get("schedule_enabled")))
        time = str(config.get("schedule_time", "08:00"))
        if self.schedule_time_input.findText(time) == -1:
            self.schedule_time_input.addItem(time)
        self.schedule_time_input.setCurrentText(time)
        period = config.get("schedule_period", "Yesterday")
        self.schedule_period_input.setCurrentText(period if period in SCHEDULE_PERIODS else "Yesterday")
        index = self.daily_contents_input.findData(config.get("daily_contents", REPORT))
        self.daily_contents_input.setCurrentIndex(max(index, 0))
        self.daily_combine_input.setCurrentIndex(0 if config.get("daily_combine", True) else 1)
        self.update_schedule_controls()
        self.show_schedule_status(config)
        self.sender_input.setText(config.get("sender_email", ""))
        self.sender_name_input.setText(config.get("sender_name", ""))
        self.refresh_sender_name_placeholder(config)
        self.recipient_input.setText(config.get("recipient_email", ""))
        self.host_input.setText(config.get("smtp_host", ""))
        self.security_input.blockSignals(True)
        self.security_input.setCurrentText(str(config.get("smtp_security", "STARTTLS")).upper())
        self.security_input.blockSignals(False)
        self.port_input.setValue(int(config.get("smtp_port") or 587))
        self.username_input.setText(config.get("smtp_username", ""))
        self.password_input.clear()
        self.update_password_placeholder(config)

    def refresh_sender_name_placeholder(self, config=None):
        """Show the default name, which follows the business name until the user types their own."""
        config = config if config is not None else load_config()
        self.sender_name_input.setPlaceholderText(f"{default_sender_name(config)} (default)")

    def update_password_placeholder(self, config):
        if self.has_saved_password(config):
            self.password_input.setPlaceholderText("A password is saved. Type a new one to replace it.")
        else:
            self.password_input.setPlaceholderText("Paste your App Password")

    @staticmethod
    def has_saved_password(config):
        username = smtp_login_name(config)
        if not username:
            return False
        try:
            return bool(get_password(username))
        except Exception:
            return False

    def update_default_port(self, security):
        if self.port_input.value() in DEFAULT_PORTS.values():
            self.port_input.setValue(DEFAULT_PORTS[security])

    def current_settings(self):
        return {
            "sender_email": self.sender_input.text().strip(),
            "sender_name": " ".join(self.sender_name_input.text().split()),
            "recipient_email": ", ".join(parse_recipients(self.recipient_input.text())),
            "smtp_host": self.host_input.text().strip(),
            "smtp_port": self.port_input.value(),
            "smtp_security": self.security_input.currentText(),
            "smtp_username": self.username_input.text().strip(),
            "schedule_enabled": self.schedule_enabled_input.isChecked(),
            "schedule_time": self.schedule_time_input.currentText(),
            "schedule_period": self.schedule_period_input.currentText(),
            "daily_contents": self.daily_contents_input.currentData(),
            "daily_combine": self.daily_combine_input.currentData(),
        }

    def save_settings(self):
        settings = self.current_settings()
        errors = validate_email_settings(settings)
        if errors:
            self.status.setText("\n".join(errors))
            return

        config = load_config()
        config.update(settings)

        password = self.password_input.text().strip()
        try:
            if password:
                save_password(smtp_login_name(config), password)
            save_config(config)
        except Exception as error:
            self.status.setText(friendly_error(error, "save your settings"))
            return

        self.recipient_input.setText(settings["recipient_email"])
        self.password_input.clear()
        self.update_password_placeholder(config)
        self.show_schedule_status(config)
        self.status.setText("Email settings saved.")
        self.settings_saved.emit()

    def test_connection(self):
        settings = self.current_settings()
        errors = validate_email_settings(settings)
        if errors:
            self.status.setText("\n".join(errors))
            return

        password = self.password_input.text().strip()
        if not password:
            try:
                password = find_app_password(settings)
            except Exception:
                password = None
        if not password:
            self.status.setText("Enter your App Password first.")
            return

        username = smtp_login_name(settings)
        self.test_button.setEnabled(False)
        self.status.setText(f"Connecting to {settings['smtp_host']}:{settings['smtp_port']}...")

        self.test_task = BackgroundTask(
            test_smtp_connection, settings["smtp_host"], settings["smtp_port"], settings["smtp_security"], username, password, parent=self
        )
        self.test_task.succeeded.connect(lambda _: self.status.setText(f"Connection works. Logged in as {username}."))
        self.test_task.failed.connect(lambda error: self.status.setText(describe_email_error(error, settings["smtp_host"], settings["smtp_port"])))
        self.test_task.finished.connect(lambda: self.test_button.setEnabled(True))
        self.test_task.start()
