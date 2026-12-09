import sys
from PySide6.QtWidgets import QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QListWidget, QStackedWidget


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
        for name in ["Dashboard", "Business Settings", "Sales Data", "Email Settings", "Report History"]:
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
        """)


def run_app():
    app = QApplication(sys.argv)
    window = SalesReporterWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    run_app()
