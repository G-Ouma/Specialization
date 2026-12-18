from PySide6.QtCore import QDate, Signal
from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QGridLayout, QLabel, QPushButton, QFrame, QComboBox, QDateEdit

from app.background import BackgroundTask
from app.config import load_config, resolve_sales_file_path, save_config
from app.email_service import describe_email_error
from app.errors import friendly_error
from app.pdf_export import choose_pdf_path, generate_pdf_html, save_pdf, saved_message, suggested_file_name
from app.pages.charts import RevenueTrendChart, TopItemsChart
from app.pages.low_stock import LowStockTable
from app.report_job import send_report_now
from app.reporting import generate_sales_report, period_range, PERIODS, ALL_DATA, CUSTOM_RANGE
from app.theme import page_heading, set_tone

METRICS = [
    ("revenue", "Total Revenue"),
    ("transactions", "Transactions"),
    ("top_item", "Top-Selling Item"),
    ("low_stock", "Low-Stock Products"),
]


class DashboardPage(QWidget):
    """Key figures for the chosen period, plus Send Report Now."""

    report_finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.send_task = None
        self.last_report = None
        self.last_config = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 25, 30, 25)
        layout.setSpacing(20)
        layout.addWidget(page_heading("Dashboard"))
        layout.addWidget(QLabel("Overview of your sales performance and inventory."))

        layout.addLayout(self.create_period_row())

        self.period_label = QLabel()
        self.period_label.setWordWrap(True)
        layout.addWidget(self.period_label)
        self.show_custom_range(False)

        # Shown above the figures so a problem with the sales file is the first thing people see.
        self.dashboard_error = QLabel()
        self.dashboard_error.setObjectName("errorBanner")
        self.dashboard_error.setWordWrap(True)
        self.dashboard_error.setVisible(False)
        layout.addWidget(self.dashboard_error)

        layout.addLayout(self.create_metric_cards())

        charts = QHBoxLayout()
        charts.setSpacing(15)
        self.trend_chart = RevenueTrendChart()
        self.top_items_chart = TopItemsChart()
        charts.addWidget(self.trend_chart, 3)
        charts.addWidget(self.top_items_chart, 2)
        layout.addLayout(charts)

        self.low_stock_table = LowStockTable()
        layout.addWidget(self.low_stock_table)


        buttons = QHBoxLayout()
        refresh_button = QPushButton("Refresh Dashboard")
        refresh_button.clicked.connect(self.refresh)
        self.send_report_button = QPushButton("Send Report Now")
        self.send_report_button.clicked.connect(self.send_report)
        buttons.addWidget(refresh_button)
        buttons.addWidget(self.send_report_button)
        self.export_pdf_button = QPushButton("Export PDF")
        self.export_pdf_button.setEnabled(False)
        self.export_pdf_button.clicked.connect(lambda: self.export_pdf())
        buttons.addWidget(self.export_pdf_button)
        buttons.addStretch()
        layout.addLayout(buttons)

        self.send_status = QLabel()
        self.send_status.setWordWrap(True)
        self.send_status.setOpenExternalLinks(True)
        layout.addWidget(self.send_status)
        layout.addStretch()

    def create_period_row(self):
        row = QHBoxLayout()
        row.addWidget(QLabel("Period"))

        self.period_selector = QComboBox()
        self.period_selector.addItems(PERIODS + [CUSTOM_RANGE])
        saved_period = load_config().get("report_period", ALL_DATA)
        self.period_selector.setCurrentText(saved_period if saved_period in PERIODS else ALL_DATA)
        self.period_selector.currentTextChanged.connect(self.change_period)
        row.addWidget(self.period_selector)

        today = QDate.currentDate()
        self.start_date = QDateEdit(today.addDays(-6))
        self.end_date = QDateEdit(today)
        self.range_to_label = QLabel("to")
        for date_edit in (self.start_date, self.end_date):
            date_edit.setCalendarPopup(True)
            date_edit.setDisplayFormat("dd MMM yyyy")
            date_edit.dateChanged.connect(lambda _: self.refresh())
        row.addWidget(self.start_date)
        row.addWidget(self.range_to_label)
        row.addWidget(self.end_date)
        row.addStretch()
        return row

    def create_metric_cards(self):
        grid = QGridLayout()
        grid.setSpacing(15)
        self.metric_labels = {}

        for index, (key, title) in enumerate(METRICS):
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

        return grid

    def show_custom_range(self, visible):
        for widget in (self.start_date, self.range_to_label, self.end_date):
            widget.setVisible(visible)

    def change_period(self, period):
        self.show_custom_range(period == CUSTOM_RANGE)
        if period in PERIODS:
            config = load_config()
            config["report_period"] = period
            save_config(config)
        self.refresh()

    def update_period_controls(self, config):
        has_date_column = bool(config.get("date_column"))
        self.period_selector.setEnabled(has_date_column)
        self.show_custom_range(has_date_column and self.period_selector.currentText() == CUSTOM_RANGE)

    def selected_period(self, config):
        """Return (period name or None, custom range or None) for the current choice."""
        if not config.get("date_column"):
            return None, None

        period = self.period_selector.currentText()
        if period != CUSTOM_RANGE:
            return period, None

        start, end = self.start_date.date().toPython(), self.end_date.date().toPython()
        if start > end:
            raise ValueError("The start date is after the end date.")
        return None, (start, end)

    def refresh(self):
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
            self.show_charts(report, config)
            self.low_stock_table.show_items(report["low_stock"])
            self.dashboard_error.clear()
            self.dashboard_error.setVisible(False)
            self.last_report, self.last_config = report, config
            self.export_pdf_button.setEnabled(True)

        except Exception as error:
            for label in self.metric_labels.values():
                label.setText("—")
            self.trend_chart.show_data([], [], empty_message="No chart while the sales data can't be read.")
            self.top_items_chart.show_data([], [], empty_message="No chart while the sales data can't be read.")
            self.low_stock_table.show_items(None, "No stock list while the sales data can't be read.")
            self.period_label.clear()
            self.last_report = None
            self.export_pdf_button.setEnabled(False)
            self.dashboard_error.setText(f"Couldn't load your sales data. {friendly_error(error)}")
            self.dashboard_error.setVisible(True)

    def show_charts(self, report, config):
        currency = config.get("currency", "")

        grouping, points = report.get("revenue_over_time", ("day", []))
        self.trend_chart.title_label.setText("Revenue by Month" if grouping == "month" else "Revenue by Day")
        no_dates = None if config.get("date_column") else "Choose a date column on the Sales Data page to see revenue by day."
        self.trend_chart.show_data([label for label, _ in points], [value for _, value in points], currency, no_dates)

        top_items = report.get("top_items")
        if top_items is None or len(top_items) == 0:
            self.top_items_chart.show_data([], [], currency)
        else:
            self.top_items_chart.show_data(list(top_items.index), list(top_items.values), currency)

    def apply_theme(self, colors):
        self.trend_chart.apply_theme(colors)
        self.top_items_chart.apply_theme(colors)
        self.low_stock_table.apply_theme(colors)

    def send_report(self):
        config = load_config()
        try:
            period, custom_range = self.selected_period(config)
        except ValueError as error:
            self.show_send_error(error, config)
            return

        self.send_report_button.setEnabled(False)
        set_tone(self.send_status)
        self.send_status.setText("Sending report...")

        self.send_task = BackgroundTask(send_report_now, config, period=period, custom_range=custom_range, parent=self)
        self.send_task.succeeded.connect(lambda recipients: self.send_status.setText(f"Report sent to {', '.join(recipients)}."))
        self.send_task.failed.connect(lambda error: self.show_send_error(error, config))
        self.send_task.finished.connect(lambda: self.send_report_button.setEnabled(True))
        self.send_task.finished.connect(self.report_finished)
        self.send_task.start()

    def export_pdf(self, path=None):
        """Save what the Dashboard shows as a PDF. path is asked for when not given."""
        if self.last_report is None:
            return
        config = self.last_config
        business_name = config.get("business_name", "My Business")
        path = path or choose_pdf_path(self, suggested_file_name(business_name, self.last_report.get("period")))
        if not path:
            return

        try:
            html = generate_pdf_html(self.last_report, config.get("currency", ""), business_name)
            saved = save_pdf(html, path)
        except Exception as error:
            set_tone(self.send_status, "error")
            self.send_status.setText(f"PDF not saved. {friendly_error(error, 'save the PDF')}")
            return

        set_tone(self.send_status)
        self.send_status.setText(saved_message(saved))

    def show_send_error(self, error, config):
        if isinstance(error, ValueError) and "Licence page" in str(error):
            message = str(error)
        elif isinstance(error, ValueError):
            message = f"{error}\nCheck the Email Settings and Sales Data pages."
        else:
            message = describe_email_error(error, config.get("smtp_host", ""), config.get("smtp_port", ""))
        set_tone(self.send_status, "error")
        self.send_status.setText(f"Report not sent.\n{message}")
