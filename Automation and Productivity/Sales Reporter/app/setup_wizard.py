"""First-run setup: business details, sales file and email in three short steps."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QStackedWidget, QVBoxLayout, QWidget,
)

from app.config import DEFAULT_CONFIG, load_config, parse_recipients, resolve_sales_file_path, save_config
from app.credentials import save_password
from app.errors import friendly_error
from app.pages.business_settings import CURRENCIES
from app.pages.email_settings import APP_PASSWORD_HELP, validate_email_settings
from app.pages.sales_data import FILE_FILTER
from app.reporting import guess_column_mapping, guess_date_column, is_supported_sales_file, read_column_names
from app.report_job import smtp_login_name
from app.theme import ACCENT, ERROR, palette

STEP_TITLES = ["Your business", "Your sales file", "Where to send the report"]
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
        self.title_label.setStyleSheet("font-size: 22px; font-weight: bold;")
        layout.addWidget(self.title_label)

        self.steps = QStackedWidget()
        self.steps.addWidget(self.create_business_step())
        self.steps.addWidget(self.create_sales_file_step())
        self.steps.addWidget(self.create_email_step())
        layout.addWidget(self.steps, 1)

        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet(f"color: {ERROR};")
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
        layout.addStretch()
        return page

    # ----- Navigation -----

    def show_step(self, index):
        self.steps.setCurrentIndex(index)
        self.step_label.setText(f"Step {index + 1} of {len(STEP_TITLES)}")
        self.title_label.setText(STEP_TITLES[index])
        self.back_button.setVisible(index > 0)
        self.next_button.setText("Finish" if index == len(STEP_TITLES) - 1 else "Next")
        self.error_label.clear()

    def go_back(self):
        self.show_step(max(0, self.steps.currentIndex() - 1))

    def go_next(self):
        index = self.steps.currentIndex()
        error = [self.check_business, self.check_sales_file, self.check_email][index]()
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
            self.file_summary.setStyleSheet(f"color: {ERROR};")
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
        self.file_summary.setStyleSheet("")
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

        config["setup_complete"] = True
        try:
            save_config(config)
        except Exception as error:
            self.error_label.setText(friendly_error(error, "save your settings"))
            return
        self.accept()

    def apply_theme(self, theme):
        colors = palette(theme)
        self.error_label.setStyleSheet(f"color: {colors['danger']};")
        self.currency_input.view().setStyleSheet(
            f"background: {colors['surface']}; color: {colors['text']}; selection-background-color: {ACCENT}; selection-color: white;"
        )
