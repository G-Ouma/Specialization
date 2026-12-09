
import sys
from PySide6.QtWidgets import QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QGridLayout, QLabel, QListWidget, QStackedWidget, QPushButton, QFrame
from app.config import load_config, resolve_sales_file_path
from app.reporting import generate_sales_report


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

        for name in ["Dashboard", "Business Settings", "Sales Data", "Email Settings", "Report History"]:
            if name == "Dashboard":
                self.pages.addWidget(self.dashboard_page)
                continue
            page = QWidget()
            page_layout = QVBoxLayout(page)
            heading = QLabel(name)
            heading.setStyleSheet("font-size: 24px; font-weight: bold;")
            description = QLabel(f"Manage your {name.lower()} here.")
            page_layout.addWidget(heading)
            page_layout.addWidget(description)
            page_layout.addStretch()
            self.pages.addWidget(page)

        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.navigation.setCurrentRow(0)

        layout.addWidget(self.navigation)
        layout.addWidget(self.pages)
        self.setCentralWidget(container)

        self.setStyleSheet("""
            QListWidget { background: #25364B; color: white; border: none; padding: 12px; font-size: 14px; }
            QListWidget::item { padding: 14px 10px; border-radius: 5px; }
            QListWidget::item:selected { background: #3B82F6; }
            QStackedWidget { background: #F4F6F9; }
            QLabel { color: #25364B; }
            QFrame#metricCard { background: white; border-radius: 8px; }
            QLabel#metricTitle { color: #64748B; font-size: 13px; }
            QLabel#metricValue { font-size: 23px; font-weight: bold; }
            QPushButton { background: #3B82F6; color: white; padding: 9px 18px; border: none; border-radius: 5px; }
            QPushButton:hover { background: #2563EB; }
        """)

        self.refresh_dashboard()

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

        refresh_button = QPushButton("Refresh Dashboard")
        refresh_button.clicked.connect(self.refresh_dashboard)
        layout.addWidget(refresh_button)
        layout.addStretch()

        return page

    def refresh_dashboard(self):
        try:
            config = load_config()
            file_path = resolve_sales_file_path(config["sales_file"])
            report = generate_sales_report(file_path, config["column_mapping"])
            metrics = report["metrics"]

            self.metric_labels["revenue"].setText(f'{config["currency"]} {metrics["total_revenue"]:,.2f}')
            self.metric_labels["transactions"].setText(f'{metrics["total_transactions"]:,}')
            self.metric_labels["top_item"].setText(str(metrics["top_selling_item"]))
            self.metric_labels["low_stock"].setText(str(len(report["low_stock"])))
            self.dashboard_error.clear()

        except Exception as error:
            for label in self.metric_labels.values():
                label.setText("—")
            self.dashboard_error.setText(f"Could not load sales data: {error}")


def run_app():
    app = QApplication(sys.argv)
    window = SalesReporterWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    run_app()
