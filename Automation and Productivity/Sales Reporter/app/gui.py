import sys
from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QGridLayout, QLabel, QListWidget, QStackedWidget, QPushButton, QFrame, QLineEdit, QComboBox, QFileDialog, QDateEdit, QScrollArea
from dotenv import load_dotenv
from app.background import BackgroundTask
from app import config as config_module
from app.config import load_config, resolve_sales_file_path, save_config
from app.email_service import describe_email_error
from app.email_settings_page import EmailSettingsPage
from app.report_history_page import ReportHistoryPage
from app.report_job import send_report_now
from app.reporting import generate_sales_report, period_range, read_column_names, is_supported_sales_file, PERIODS, ALL_DATA, CUSTOM_RANGE

COLUMN_FIELDS = [
    ("transaction_id", "Transaction ID"),
    ("item_name", "Product Name"),
    ("quantity_sold", "Quantity Sold"),
    ("price", "Unit Price"),
    ("stock_on_hand", "Stock on Hand"),
    ("restock_level", "Restock Level"),
]
NO_DATE_COLUMN = "(No date column)"


def scrollable(page):
    """Wrap a page so it scrolls instead of cutting off content on small windows."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setWidget(page)
    return area


class SalesReporterWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Daily Sales Reporter")
        self.setMinimumSize(1000, 650)

        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.navigation = QListWidget()
        self.navigation.setFixedWidth(210)
        self.navigation.addItems(["Dashboard", "Business Settings", "Sales Data", "Email Settings", "Report History"])

        self.pages = QStackedWidget()
        self.dashboard_page = self.create_dashboard_page()
        self.business_settings_page = self.create_business_settings_page()

        self.pages.addWidget(self.dashboard_page)
        self.pages.addWidget(self.business_settings_page)
        self.sales_data_page = self.create_sales_data_page()
        self.pages.addWidget(scrollable(self.sales_data_page))
        self.email_settings_page = EmailSettingsPage()
        self.pages.addWidget(self.email_settings_page)
        self.send_task = None

        self.report_history_page = ReportHistoryPage()
        self.pages.addWidget(self.report_history_page)

        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.pages.currentChanged.connect(self.page_shown)
        self.navigation.setCurrentRow(0)

        self.theme_selector = QComboBox()
        self.theme_selector.addItems(["Light", "Dark"])
        self.theme_selector.setCurrentText(load_config().get("theme", "Light"))
        self.theme_selector.currentTextChanged.connect(self.change_theme)

        sidebar = QWidget()
        sidebar.setFixedWidth(210)
        sidebar.setStyleSheet("background: #25364B;")
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 10)
        sidebar_layout.addWidget(self.navigation, 1)
        appearance_label = QLabel("Appearance")
        appearance_label.setStyleSheet("color: white; padding: 8px 10px;")
        sidebar_layout.addWidget(appearance_label)
        sidebar_layout.addWidget(self.theme_selector)

        layout.addWidget(sidebar)
        layout.addWidget(self.pages)
        self.setCentralWidget(container)

        self.apply_theme(load_config().get("theme", "Light"))

        self.refresh_dashboard()

    def page_shown(self, index):
        if self.pages.widget(index) is self.report_history_page:
            self.report_history_page.refresh()

    def change_theme(self, theme):
        config = load_config()
        config["theme"] = theme
        save_config(config)
        self.apply_theme(theme)


    def apply_theme(self, theme):
        dark = theme == "Dark"
        background = "#1E293B" if dark else "#F4F6F9"
        surface = "#334155" if dark else "white"
        text = "#F1F5F9" if dark else "#25364B"
        muted = "#CBD5E1" if dark else "#64748B"
        border = "#475569" if dark else "#CBD5E1"

        self.setStyleSheet(f"""
            QWidget {{ color: {text}; }}
            QMainWindow, QStackedWidget, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {background}; }}
            QListWidget {{ background: #25364B; color: white; border: none; padding: 12px; font-size: 14px; }}
            QListWidget::item {{ padding: 14px 10px; border-radius: 5px; }}
            QListWidget::item:selected {{ background: #3B82F6; }}
            QStackedWidget {{ background: {background}; }}
            QFrame#metricCard {{ background: {surface}; border-radius: 8px; }}
            QLabel#metricTitle {{ color: {muted}; font-size: 13px; }}
            QLabel#metricValue {{ color: {text}; font-size: 23px; font-weight: bold; }}
            QPushButton {{ background: #3B82F6; color: white; padding: 9px 18px; border: none; border-radius: 5px; }}
            QPushButton:hover {{ background: #2563EB; }}
            QPushButton:disabled {{ background: {border}; color: {muted}; }}
            QLineEdit, QComboBox, QSpinBox, QDateEdit {{ background: {surface}; color: {text}; border: 1px solid {border}; border-radius: 5px; padding: 10px; font-size: 14px; }}
            QComboBox QAbstractItemView {{ background: {surface}; color: {text}; selection-background-color: #3B82F6; selection-color: white; }}
            QTableWidget {{ background: {surface}; color: {text}; border: 1px solid {border}; border-radius: 5px; gridline-color: {border}; selection-background-color: #3B82F6; selection-color: white; }}
            QHeaderView::section {{ background: {background}; color: {muted}; border: none; border-bottom: 1px solid {border}; padding: 6px; font-weight: bold; }}
        """)

        if hasattr(self, "currency_input"):
            self.currency_input.setStyleSheet(f"QComboBox {{ background: {surface}; color: {text}; border: 1px solid {border}; padding: 10px; }}")
            self.currency_input.view().setStyleSheet(f"background: {surface}; color: {text}; selection-background-color: #3B82F6; selection-color: white;")

    def create_dashboard_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 25, 30, 25)
        layout.setSpacing(20)

        heading = QLabel("Dashboard")
        heading.setStyleSheet("font-size: 26px; font-weight: bold;")
        layout.addWidget(heading)

        description = QLabel("Overview of your sales performance and inventory.")
        layout.addWidget(description)

        period_row = QHBoxLayout()
        period_row.addWidget(QLabel("Period"))
        self.period_selector = QComboBox()
        self.period_selector.addItems(PERIODS + [CUSTOM_RANGE])
        saved_period = load_config().get("report_period", ALL_DATA)
        self.period_selector.setCurrentText(saved_period if saved_period in PERIODS else ALL_DATA)
        self.period_selector.currentTextChanged.connect(self.change_period)
        period_row.addWidget(self.period_selector)

        today = QDate.currentDate()
        self.start_date = QDateEdit(today.addDays(-6))
        self.end_date = QDateEdit(today)
        self.range_to_label = QLabel("to")
        for date_edit in (self.start_date, self.end_date):
            date_edit.setCalendarPopup(True)
            date_edit.setDisplayFormat("dd MMM yyyy")
            date_edit.dateChanged.connect(lambda _: self.refresh_dashboard())
        period_row.addWidget(self.start_date)
        period_row.addWidget(self.range_to_label)
        period_row.addWidget(self.end_date)
        period_row.addStretch()
        layout.addLayout(period_row)

        self.period_label = QLabel()
        self.period_label.setWordWrap(True)
        layout.addWidget(self.period_label)
        self.show_custom_range(False)

        grid = QGridLayout()
        grid.setSpacing(15)
        self.metric_labels = {}

        metrics = [
            ("revenue", "Total Revenue"),
            ("transactions", "Transactions"),
            ("top_item", "Top-Selling Item"),
            ("low_stock", "Low-Stock Products")
        ]

        for index, (key, title) in enumerate(metrics):
            card = QFrame()
            card.setObjectName("metricCard")
            card_layout = QVBoxLayout(card)
            title_label = QLabel(title)
            title_label.setObjectName("metricTitle")
            value_label = QLabel("—")
            value_label.setObjectName("metricValue")
            value_label.setWordWrap(True)
            card_layout.addWidget(title_label)
            card_layout.addWidget(value_label)
            self.metric_labels[key] = value_label
            grid.addWidget(card, index // 2, index % 2)

        layout.addLayout(grid)

        self.dashboard_error = QLabel()
        self.dashboard_error.setStyleSheet("color: #DC2626;")
        self.dashboard_error.setWordWrap(True)
        layout.addWidget(self.dashboard_error)

        buttons = QHBoxLayout()
        refresh_button = QPushButton("Refresh Dashboard")
        refresh_button.clicked.connect(self.refresh_dashboard)
        self.send_report_button = QPushButton("Send Report Now")
        self.send_report_button.clicked.connect(self.send_report)
        buttons.addWidget(refresh_button)
        buttons.addWidget(self.send_report_button)
        buttons.addStretch()
        layout.addLayout(buttons)

        self.send_status = QLabel()
        self.send_status.setWordWrap(True)
        layout.addWidget(self.send_status)
        layout.addStretch()

        return page

    def show_custom_range(self, visible):
        for widget in (self.start_date, self.range_to_label, self.end_date):
            widget.setVisible(visible)

    def change_period(self, period):
        self.show_custom_range(period == CUSTOM_RANGE)
        if period in PERIODS:
            config = load_config()
            config["report_period"] = period
            save_config(config)
        self.refresh_dashboard()

    def update_period_controls(self, config):
        has_date_column = bool(config.get("date_column"))
        self.period_selector.setEnabled(has_date_column)
        if not has_date_column:
            self.show_custom_range(False)
        else:
            self.show_custom_range(self.period_selector.currentText() == CUSTOM_RANGE)

    def selected_period(self, config):
        """Return (period name or None, custom range or None) for the dashboard's current choice."""
        if not config.get("date_column"):
            return None, None

        period = self.period_selector.currentText()
        if period != CUSTOM_RANGE:
            return period, None

        start, end = self.start_date.date().toPython(), self.end_date.date().toPython()
        if start > end:
            raise ValueError("The start date is after the end date.")
        return None, (start, end)

    def refresh_dashboard(self):
        try:
            config = load_config()
            self.update_period_controls(config)
            period, custom_range = self.selected_period(config)
            date_range = custom_range or (period_range(period) if period else None)

            file_path = resolve_sales_file_path(config["sales_file"])
            report = generate_sales_report(file_path, config["column_mapping"], config.get("date_column") or None, date_range)
            metrics = report["metrics"]

            if config.get("date_column"):
                self.period_label.setText(f"Showing {report.get('period', '')}.")
            else:
                self.period_label.setText("Showing all sales in the file. Choose a date column on the Sales Data page to filter by date.")

            self.metric_labels["revenue"].setText(f'{config["currency"]} {metrics["total_revenue"]:,.2f}')
            self.metric_labels["transactions"].setText(f'{metrics["total_transactions"]:,}')
            self.metric_labels["top_item"].setText(str(metrics["top_selling_item"]))
            self.metric_labels["low_stock"].setText(str(len(report["low_stock"])))
            self.dashboard_error.clear()

        except Exception as error:
            for label in self.metric_labels.values():
                label.setText("—")
            self.period_label.clear()
            self.dashboard_error.setText(f"Could not load sales data: {error}")

    def send_report(self):
        config = load_config()
        try:
            period, custom_range = self.selected_period(config)
        except ValueError as error:
            self.show_send_error(error, config)
            return

        self.send_report_button.setEnabled(False)
        self.send_status.setText("Sending report...")

        self.send_task = BackgroundTask(send_report_now, config, period=period, custom_range=custom_range, parent=self)
        self.send_status.setStyleSheet("")
        self.send_task.succeeded.connect(lambda recipients: self.send_status.setText(f"Report sent to {', '.join(recipients)}."))
        self.send_task.failed.connect(lambda error: self.show_send_error(error, config))
        self.send_task.finished.connect(lambda: self.send_report_button.setEnabled(True))
        self.send_task.finished.connect(self.report_history_page.refresh)
        self.send_task.start()

    def show_send_error(self, error, config):
        if isinstance(error, ValueError):
            message = f"{error}\nCheck the Email Settings and Sales Data pages."
        else:
            message = describe_email_error(error, config.get("smtp_host", ""), config.get("smtp_port", ""))
        self.send_status.setStyleSheet("color: #DC2626;")
        self.send_status.setText(f"Report not sent.\n{message}")

    def closeEvent(self, event):
        # Let a send or connection test finish so Qt doesn't destroy a running thread.
        for task in (self.send_task, self.email_settings_page.test_task):
            if task is not None and task.isRunning():
                task.wait()
        super().closeEvent(event)

    def create_business_settings_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 25, 30, 25)
        layout.setSpacing(15)

        heading = QLabel("Business Settings")
        heading.setStyleSheet("font-size: 26px; font-weight: bold;")
        layout.addWidget(heading)
        layout.addWidget(QLabel("Configure your business information and reporting currency."))

        layout.addWidget(QLabel("Business Name"))
        self.business_name_input = QLineEdit()
        self.business_name_input.setPlaceholderText("Enter your business name")
        layout.addWidget(self.business_name_input)

        layout.addWidget(QLabel("Reporting Currency"))
        self.currency_input = QComboBox()
        self.currency_input.addItems(["KES", "USD", "EUR", "GBP", "TZS", "UGX", "ZAR"])
        self.currency_input.setStyleSheet("""
            QComboBox { background: white; color: #25364B; border: 1px solid #CBD5E1; padding: 10px; }
            QComboBox QAbstractItemView { background: white; color: #25364B; selection-background-color: #3B82F6; selection-color: white; }
        """)
        self.currency_input.view().setStyleSheet("background: white; color: #25364B; selection-background-color: #3B82F6; selection-color: white;")
        layout.addWidget(self.currency_input)

        save_button = QPushButton("Save Business Settings")
        save_button.clicked.connect(self.save_business_settings)
        layout.addWidget(save_button)

        self.business_settings_status = QLabel()
        layout.addWidget(self.business_settings_status)
        layout.addStretch()

        self.data_folder_label = QLabel(f"Settings and report history are saved in: {config_module.CONFIG_PATH.parent}")
        self.data_folder_label.setWordWrap(True)
        self.data_folder_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.data_folder_label.setObjectName("metricTitle")
        layout.addWidget(self.data_folder_label)

        self.load_business_settings()
        return page

    def load_business_settings(self):
        config = load_config()
        self.business_name_input.setText(config["business_name"])
        currency = config["currency"]
        if self.currency_input.findText(currency) == -1:
            self.currency_input.addItem(currency)
        self.currency_input.setCurrentText(currency)

    def save_business_settings(self):
        config = load_config()
        business_name = self.business_name_input.text().strip()

        if not business_name:
            self.business_settings_status.setText("Business name is required.")
            return

        config["business_name"] = business_name
        config["currency"] = self.currency_input.currentText()

        try:
            save_config(config)
            self.business_settings_status.setText("Business settings saved successfully.")
            self.refresh_dashboard()
        except Exception as error:
            self.business_settings_status.setText(f"Could not save settings: {error}")

    def create_sales_data_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        heading = QLabel("Sales Data")
        heading.setStyleSheet("font-size: 24px; font-weight: bold;")
        description = QLabel("Select the CSV or Excel (.xlsx) file containing your sales records, then match each field to a column heading. For Excel, the first sheet is used.")
        description.setWordWrap(True)

        self.sales_file_input = QLineEdit()
        self.sales_file_input.setPlaceholderText("Select your sales file (.csv or .xlsx)")
        self.sales_file_input.textEdited.connect(lambda _: self.save_sales_button.setEnabled(True))
        self.sales_file_status = QLabel("")
        self.sales_file_status.setWordWrap(True)

        browse_button = QPushButton("Browse")
        browse_button.clicked.connect(self.browse_sales_file)

        self.save_sales_button = QPushButton("Save Sales Data Settings")
        self.save_sales_button.clicked.connect(self.save_sales_file)

        file_layout = QHBoxLayout()
        file_layout.addWidget(self.sales_file_input)
        file_layout.addWidget(browse_button)

        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addLayout(file_layout)

        self.column_selectors = {}
        for field, label in COLUMN_FIELDS:
            layout.addWidget(QLabel(label))
            selector = QComboBox()
            selector.setPlaceholderText("Select a column")
            selector.currentIndexChanged.connect(lambda _: self.save_sales_button.setEnabled(True))
            self.column_selectors[field] = selector
            layout.addWidget(selector)

        layout.addWidget(QLabel("Sale Date (optional, lets you report on Today, This week and so on)"))
        self.date_selector = QComboBox()
        self.date_selector.addItem(NO_DATE_COLUMN)
        self.date_selector.currentIndexChanged.connect(lambda _: self.save_sales_button.setEnabled(True))
        layout.addWidget(self.date_selector)

        layout.addWidget(self.save_sales_button)
        layout.addWidget(self.sales_file_status)
        layout.addStretch()

        config = load_config()
        self.sales_file_input.setText(config.get("sales_file", ""))
        self.loaded_columns_path = None
        try:
            self.load_column_options(config.get("sales_file", ""))
        except Exception:
            pass
        self.save_sales_button.setEnabled(False)

        return page

    def load_column_options(self, file_path, auto_match_date=False):
        """Fill each column dropdown with the file's headings and select the saved or matching one."""
        columns = read_column_names(resolve_sales_file_path(file_path))

        config = load_config()
        saved_mapping = config.get("column_mapping", {})
        for field, selector in self.column_selectors.items():
            selector.clear()
            selector.addItems(columns)
            choice = saved_mapping.get(field, "")
            if choice not in columns:
                choice = field if field in columns else ""
            selector.setCurrentIndex(columns.index(choice) if choice else -1)

        self.date_selector.clear()
        self.date_selector.addItems([NO_DATE_COLUMN] + columns)
        date_choice = config.get("date_column", "")
        if date_choice not in columns:
            date_choice = next((column for column in columns if "date" in column.lower()), "") if auto_match_date else ""
        self.date_selector.setCurrentText(date_choice or NO_DATE_COLUMN)

        self.loaded_columns_path = file_path
        return columns

    def browse_sales_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Select Sales File", "", "Sales files (*.csv *.xlsx);;CSV files (*.csv);;Excel workbooks (*.xlsx)")
        if file_path:
            try:
                self.sales_file_input.setText(file_path)
                columns = self.load_column_options(file_path, auto_match_date=True)
                self.save_sales_button.setEnabled(True)
                self.sales_file_status.setText(f"Found {len(columns)} columns. Map each field to the correct heading.")

            except Exception as error:
                self.sales_file_status.setText(f"Could not read the sales file: {error}")

    def save_sales_file(self):
        file_path = self.sales_file_input.text().strip()
        if not file_path or not is_supported_sales_file(file_path):
            self.sales_file_status.setText("Please select a .csv or .xlsx sales file.")
            return
        if not resolve_sales_file_path(file_path).is_file():
            self.sales_file_status.setText("The selected file does not exist.")
            return

        if file_path != self.loaded_columns_path:
            try:
                self.load_column_options(file_path, auto_match_date=True)
            except Exception as error:
                self.sales_file_status.setText(f"Could not read the sales file: {error}")
                return

        mapping = {field: selector.currentText() for field, selector in self.column_selectors.items()}
        unmapped = [label for field, label in COLUMN_FIELDS if not mapping[field]]
        if unmapped:
            self.sales_file_status.setText(f"Select a column for: {', '.join(unmapped)}.")
            return

        date_column = "" if self.date_selector.currentText() == NO_DATE_COLUMN else self.date_selector.currentText()
        chosen = list(mapping.values()) + ([date_column] if date_column else [])
        duplicates = sorted({column for column in chosen if chosen.count(column) > 1})
        if duplicates:
            self.sales_file_status.setText(f"Each field needs its own column. Used more than once: {', '.join(duplicates)}.")
            return

        config = load_config()
        config["sales_file"] = file_path
        config["column_mapping"] = mapping
        config["date_column"] = date_column
        try:
            save_config(config)
        except Exception as error:
            self.sales_file_status.setText(f"Could not save settings: {error}")
            return

        self.sales_file_status.setText("Sales data settings saved successfully.")
        self.save_sales_button.setEnabled(False)
        self.refresh_dashboard()

def run_app():
    load_dotenv()
    app = QApplication(sys.argv)
    window = SalesReporterWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    run_app()
