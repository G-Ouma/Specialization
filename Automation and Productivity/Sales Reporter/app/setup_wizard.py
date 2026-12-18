"""First-run setup: business details, sales file, email and the morning email in four short steps."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QStackedWidget, QVBoxLayout, QWidget,
)

from app.config import DEFAULT_CONFIG, load_config, parse_recipients, resolve_sales_file_path, save_config
from app.credentials import save_password
from app.daily_job import BOTH, CONTENTS, TODO
from app.errors import friendly_error
from app.pages.business_settings import CURRENCIES
from app.pages.email_settings import APP_PASSWORD_HELP, validate_email_settings
from app.support import app_password_steps_html
from app.pages.sales_data import FILE_FILTER
from app.scheduler import SCHEDULE_PERIODS, SCHEDULE_TIMES
from app.reporting import guess_column_mapping, guess_date_column, is_supported_sales_file, read_column_names
from app.report_job import smtp_login_name
from app.theme import ACCENT, set_tone

STEP_TITLES = ["Your business", "Your sales file", "Where to send the report", "Your morning email"]
SAMPLE_FILE = DEFAULT_CONFIG["sales_file"]


def step_page(intro):
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(12)
    text = QLabel(intro)
    text.setWordWrap(True)
    layout.addWidget(text)
    return page, layout


class SetupWizard(QDialog):
    """Walks a new user through the settings the report needs. Settings are saved only on Finish."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Set up Daily Sales Reporter")
        self.setMinimumSize(620, 520)
        self.config = load_config()
        # Fields the wizard couldn't match to a column, for the main window to point out after Finish.
        self.unmatched_fields = []
        self.column_mapping = dict(self.config["column_mapping"])
        self.date_column = self.config.get("date_column", "")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 25, 30, 20)
        layout.setSpacing(12)

        self.step_label = QLabel()
        self.step_label.setObjectName("metricTitle")
        layout.addWidget(self.step_label)
        self.title_label = QLabel()
        self.title_label.setObjectName("stepHeading")
        layout.addWidget(self.title_label)

        self.steps = QStackedWidget()
        self.steps.addWidget(self.create_business_step())
        self.steps.addWidget(self.create_sales_file_step())
        self.steps.addWidget(self.create_email_step())
        self.steps.addWidget(self.create_schedule_step())
        layout.addWidget(self.steps, 1)

        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        set_tone(self.error_label, "error")
        layout.addWidget(self.error_label)

        buttons = QHBoxLayout()
        self.skip_button = QPushButton("Skip setup")
        self.skip_button.setFlat(True)
        self.skip_button.setObjectName("linkButton")
        self.skip_button.clicked.connect(self.skip)
        self.back_button = QPushButton("Back")
        self.back_button.clicked.connect(self.go_back)
        self.next_button = QPushButton("Next")
        self.next_button.setDefault(True)
        self.next_button.clicked.connect(self.go_next)
        buttons.addWidget(self.skip_button)
        buttons.addStretch()
        buttons.addWidget(self.back_button)
        buttons.addWidget(self.next_button)
        layout.addLayout(buttons)

        self.show_step(0)

    # ----- Steps -----

    def create_business_step(self):
        page, layout = step_page(
            "Welcome! This takes about two minutes. You can change any of it later from the sidebar."
        )
        form = QFormLayout()
        form.setSpacing(10)
        self.business_name_input = QLineEdit()
        self.business_name_input.setPlaceholderText("For example, Oludhe Retail")
        if self.config["business_name"] != DEFAULT_CONFIG["business_name"]:
            self.business_name_input.setText(self.config["business_name"])
        form.addRow("Business name", self.business_name_input)

        self.currency_input = QComboBox()
        self.currency_input.addItems(CURRENCIES)
        if self.currency_input.findText(self.config["currency"]) == -1:
            self.currency_input.addItem(self.config["currency"])
        self.currency_input.setCurrentText(self.config["currency"])
        form.addRow("Currency", self.currency_input)
        layout.addLayout(form)
        layout.addStretch()
        return page

    def create_sales_file_step(self):
        page, layout = step_page(
            "Choose the CSV or Excel (.xlsx) file where you record sales. Each row should be one sale, "
            "with the product, quantity, price, stock left and the level at which you reorder."
        )
        row = QHBoxLayout()
        self.sales_file_input = QLineEdit()
        self.sales_file_input.setReadOnly(True)
        self.sales_file_input.setText(self.config.get("sales_file", ""))
        browse_button = QPushButton("Browse")
        browse_button.clicked.connect(self.browse_sales_file)
        row.addWidget(self.sales_file_input)
        row.addWidget(browse_button)
        layout.addLayout(row)

        self.sample_button = QPushButton("Use the sample file to try the app")
        self.sample_button.setFlat(True)
        self.sample_button.setObjectName("linkButton")
        self.sample_button.clicked.connect(lambda: self.choose_sales_file(SAMPLE_FILE))
        layout.addWidget(self.sample_button, 0, Qt.AlignmentFlag.AlignLeft)

        self.file_summary = QLabel()
        self.file_summary.setWordWrap(True)
        layout.addWidget(self.file_summary)
        layout.addStretch()

        self.choose_sales_file(self.config.get("sales_file", ""))
        return page

    def create_email_step(self):
        page, layout = step_page(
            "The app emails a summary of your sales and low stock. You can skip this and add it later on the Email Settings page."
        )
        form = QFormLayout()
        form.setSpacing(10)
        self.sender_input = QLineEdit(self.config.get("sender_email", ""))
        self.sender_input.setPlaceholderText("you@gmail.com")
        form.addRow("Send from (Gmail)", self.sender_input)
        self.recipient_input = QLineEdit(self.config.get("recipient_email", ""))
        self.recipient_input.setPlaceholderText("owner@example.com, manager@example.com")
        form.addRow("Send to", self.recipient_input)
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setPlaceholderText("Paste your App Password")
        form.addRow("App Password", self.password_input)
        layout.addLayout(form)

        help_label = QLabel(
            "Gmail needs an <a href='" + APP_PASSWORD_HELP + f"' style='color: {ACCENT};'>App Password</a>, "
            "not your normal password. It is kept in Windows Credential Manager, never in a file. "
            "Using another email provider? Finish here, then set the server on the Email Settings page."
        )
        help_label.setOpenExternalLinks(True)
        help_label.setWordWrap(True)
        help_label.setObjectName("metricTitle")
        layout.addWidget(help_label)

        self.app_password_steps = QLabel(app_password_steps_html(ACCENT))
        self.app_password_steps.setOpenExternalLinks(True)
        self.app_password_steps.setWordWrap(True)
        self.app_password_steps.hide()
        self.steps_toggle = QPushButton("Show me how to get an App Password")
        self.steps_toggle.setFlat(True)
        self.steps_toggle.setObjectName("linkButton")
        self.steps_toggle.clicked.connect(self.toggle_app_password_steps)
        layout.addWidget(self.steps_toggle, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.app_password_steps)
        layout.addStretch()
        return page

    def toggle_app_password_steps(self):
        showing = not self.app_password_steps.isVisible()
        self.app_password_steps.setVisible(showing)
        self.steps_toggle.setText("Hide the steps" if showing else "Show me how to get an App Password")

    def create_schedule_step(self):
        page, layout = step_page(
            "The app can email you every morning on its own: the sales report, your to-do list, or both. "
            "It keeps running in the system tray to do this. You can change this later on the Email Settings page."
        )
        self.schedule_enabled_input = QCheckBox("Send a morning email automatically every day")
        self.schedule_enabled_input.setChecked(True)
        self.schedule_enabled_input.toggled.connect(self.update_schedule_controls)
        layout.addWidget(self.schedule_enabled_input)

        form = QFormLayout()
        form.setSpacing(10)
        self.daily_contents_input = QComboBox()
        for key, label in CONTENTS.items():
            self.daily_contents_input.addItem(label, key)
        self.daily_contents_input.setCurrentIndex(max(0, self.daily_contents_input.findData(self.config.get("daily_contents", "report"))))
        self.daily_contents_input.currentIndexChanged.connect(self.update_schedule_controls)
        form.addRow("Send", self.daily_contents_input)
        self.daily_combine_input = QComboBox()
        self.daily_combine_input.addItem("One email", True)
        self.daily_combine_input.addItem("Two separate emails", False)
        self.daily_combine_input.setCurrentIndex(0 if self.config.get("daily_combine", True) else 1)
        form.addRow("Send both as", self.daily_combine_input)
        self.schedule_time_input = QComboBox()
        self.schedule_time_input.addItems(SCHEDULE_TIMES)
        time = str(self.config.get("schedule_time", "08:00"))
        if self.schedule_time_input.findText(time) == -1:
            self.schedule_time_input.addItem(time)
        self.schedule_time_input.setCurrentText(time)
        form.addRow("Send at", self.schedule_time_input)
        self.schedule_period_input = QComboBox()
        self.schedule_period_input.addItems(SCHEDULE_PERIODS)
        self.schedule_period_input.setCurrentText(self.config.get("schedule_period", "Yesterday"))
        form.addRow("Report on", self.schedule_period_input)
        layout.addLayout(form)

        self.schedule_note = QLabel()
        self.schedule_note.setWordWrap(True)
        self.schedule_note.setObjectName("metricTitle")
        layout.addWidget(self.schedule_note)
        layout.addStretch()
        return page

    def update_schedule_controls(self, *_):
        """Only offer the morning email once there's somewhere to send it."""
        can_send = not self.email_skipped()
        enabled = can_send and self.schedule_enabled_input.isChecked()
        contents = self.daily_contents_input.currentData()
        self.schedule_enabled_input.setEnabled(can_send)
        self.daily_contents_input.setEnabled(enabled)
        self.schedule_time_input.setEnabled(enabled)
        self.schedule_period_input.setEnabled(enabled and contents != TODO)
        self.daily_combine_input.setEnabled(enabled and contents == BOTH)
        if not can_send:
            note = "You skipped the email step, so there's nowhere to send a morning email yet. Turn it on later on the Email Settings page."
        elif not self.date_column and contents != TODO:
            note = "Your sales file has no date column, so each report covers the whole file whatever you pick for \"Report on\"."
        else:
            note = "The PC needs to be on and signed in. If it's off at that time, the email goes out when you next sign in that day."
        self.schedule_note.setText(note)

    def schedule_settings(self):
        if self.email_skipped():
            return {"schedule_enabled": False}
        return {
            "schedule_enabled": self.schedule_enabled_input.isChecked(),
            "daily_contents": self.daily_contents_input.currentData(),
            "daily_combine": bool(self.daily_combine_input.currentData()),
            "schedule_time": self.schedule_time_input.currentText(),
            "schedule_period": self.schedule_period_input.currentText(),
        }

    # ----- Navigation -----

    def show_step(self, index):
        self.steps.setCurrentIndex(index)
        self.step_label.setText(f"Step {index + 1} of {len(STEP_TITLES)}")
        self.title_label.setText(STEP_TITLES[index])
        self.back_button.setVisible(index > 0)
        self.next_button.setText("Finish" if index == len(STEP_TITLES) - 1 else "Next")
        self.error_label.clear()
        if STEP_TITLES[index] == "Your morning email":
            self.update_schedule_controls()

    def go_back(self):
        self.show_step(max(0, self.steps.currentIndex() - 1))

    def go_next(self):
        index = self.steps.currentIndex()
        error = [self.check_business, self.check_sales_file, self.check_email, lambda: ""][index]()
        if error:
            self.error_label.setText(error)
            return
        if index < len(STEP_TITLES) - 1:
            self.show_step(index + 1)
        else:
            self.finish()

    def skip(self):
        # Remember the choice so the wizard doesn't come back on every launch.
        config = load_config()
        config["setup_complete"] = True
        save_config(config)
        self.reject()

    # ----- Checks -----

    def check_business(self):
        if not self.business_name_input.text().strip():
            return "Enter your business name. It appears at the top of each report."
        return ""

    def check_sales_file(self):
        if not self.sales_file_input.text().strip():
            return "Choose your sales file, or use the sample file to try the app."
        if not self.file_ok:
            return self.file_summary.text()
        return ""

    def email_settings(self):
        return {
            "sender_email": self.sender_input.text().strip(),
            "recipient_email": ", ".join(parse_recipients(self.recipient_input.text())),
        }

    def email_skipped(self):
        settings = self.email_settings()
        return not (settings["sender_email"] or settings["recipient_email"] or self.password_input.text().strip())

    def check_email(self):
        if self.email_skipped():
            return ""
        settings = {**self.email_settings(), "smtp_host": self.config.get("smtp_host") or DEFAULT_CONFIG["smtp_host"]}
        errors = validate_email_settings(settings)
        return "\n".join(errors)

    # ----- Sales file -----

    def browse_sales_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Choose your sales file", "", FILE_FILTER)
        if file_path:
            self.choose_sales_file(file_path)

    def choose_sales_file(self, file_path):
        """Read the file's headings and match them to the report's fields."""
        self.sales_file_input.setText(file_path)
        self.file_ok = False
        self.unmatched_fields = []
        if not file_path:
            self.file_summary.clear()
            return

        try:
            if not is_supported_sales_file(file_path):
                raise ValueError("Choose a .csv or .xlsx file.")
            path = resolve_sales_file_path(file_path)
            if not path.is_file():
                raise ValueError("That file can't be found. It may have been moved or renamed.")
            columns = read_column_names(path)
        except Exception as error:
            set_tone(self.file_summary, "error")
            self.file_summary.setText(friendly_error(error))
            return

        mapping, unmatched = guess_column_mapping(columns)
        self.column_mapping = {**self.config["column_mapping"], **mapping}
        self.unmatched_fields = unmatched
        self.date_column = guess_date_column(columns, exclude=set(mapping.values()))
        self.file_ok = True

        name = Path(str(file_path)).name
        found = f"Found {len(columns)} columns in {name}."
        if unmatched:
            readable = ", ".join(field.replace("_", " ") for field in unmatched)
            detail = f" Couldn't tell which column holds: {readable}. After Finish, the Sales Data page opens so you can pick them."
        else:
            detail = " All the columns the report needs were matched."
        if self.date_column:
            detail += f" Sale dates come from \"{self.date_column}\", so you can report on Today or This week."
        if file_path == SAMPLE_FILE:
            found = "This is the sample file that comes with the app, so you can try it out. Choose your own file with Browse when you're ready."
            detail = ""
        set_tone(self.file_summary)
        self.file_summary.setText(found + detail)

    # ----- Finish -----

    def finish(self):
        config = load_config()
        config["business_name"] = self.business_name_input.text().strip()
        config["currency"] = self.currency_input.currentText()
        config["sales_file"] = self.sales_file_input.text().strip()
        config["column_mapping"] = self.column_mapping
        config["date_column"] = self.date_column

        if not self.email_skipped():
            config.update(self.email_settings())
            password = self.password_input.text().strip()
            if password:
                try:
                    save_password(smtp_login_name(config), password)
                except Exception as error:
                    self.error_label.setText(friendly_error(error, "save the App Password"))
                    return

        config.update(self.schedule_settings())
        config["setup_complete"] = True
        try:
            save_config(config)
        except Exception as error:
            self.error_label.setText(friendly_error(error, "save your settings"))
            return
        self.accept()
