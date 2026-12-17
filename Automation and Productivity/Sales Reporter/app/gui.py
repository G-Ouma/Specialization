import sys

from dotenv import load_dotenv
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox, QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QListWidget, QStackedWidget, QFrame, QComboBox, QScrollArea

from app.config import load_config, needs_setup, save_config, set_aside_broken_config
from app.errors import friendly_error
from app.pages.business_settings import BusinessSettingsPage
from app.pages.dashboard import DashboardPage
from app.pages.email_settings import EmailSettingsPage
from app.pages.report_history import ReportHistoryPage
from app.pages.sales_data import SalesDataPage
from app.setup_wizard import SetupWizard
from app.theme import ACCENT, SIDEBAR_CONTROL, build_stylesheet, palette

PAGE_NAMES = ["Dashboard", "Business Settings", "Sales Data", "Email Settings", "Report History"]


def scrollable(page):
    """Wrap a page so it scrolls instead of cutting off content on small windows."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setWidget(page)
    return area


class SalesReporterWindow(QMainWindow):
    """The main window: a sidebar on the left and one page at a time on the right."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Daily Sales Reporter")
        self.setMinimumSize(1000, 650)

        self.dashboard_page = DashboardPage()
        self.business_settings_page = BusinessSettingsPage()
        self.sales_data_page = SalesDataPage()
        self.email_settings_page = EmailSettingsPage()
        self.report_history_page = ReportHistoryPage()

        self.business_settings_page.settings_saved.connect(self.dashboard_page.refresh)
        self.sales_data_page.settings_saved.connect(self.dashboard_page.refresh)
        self.dashboard_page.report_finished.connect(self.report_history_page.refresh)
        self.business_settings_page.setup_requested.connect(self.run_setup_wizard)

        self.pages = QStackedWidget()
        for page in (scrollable(self.dashboard_page), self.business_settings_page, scrollable(self.sales_data_page), self.email_settings_page, self.report_history_page):
            self.pages.addWidget(page)

        self.navigation = QListWidget()
        self.navigation.setFixedWidth(210)
        self.navigation.addItems(PAGE_NAMES)
        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.pages.currentChanged.connect(self.page_shown)
        self.navigation.setCurrentRow(0)

        theme = load_config().get("theme", "Light")
        self.theme_selector = QComboBox()
        self.theme_selector.setObjectName("themeSelector")
        # The popup list ignores the window stylesheet on some platforms (Windows), so style it directly.
        self.theme_selector.view().setStyleSheet(f"background: {SIDEBAR_CONTROL}; color: white; selection-background-color: {ACCENT}; selection-color: white;")
        self.theme_selector.view().parentWidget().setStyleSheet(f"background: {SIDEBAR_CONTROL};")
        self.theme_selector.addItems(["Light", "Dark"])
        self.theme_selector.setCurrentText(theme)
        self.theme_selector.currentTextChanged.connect(self.change_theme)

        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.create_sidebar())
        layout.addWidget(self.pages)
        self.setCentralWidget(container)

        self.apply_theme(theme)
        self.dashboard_page.refresh()

    def create_sidebar(self):
        # Colours live in the theme stylesheet (QWidget#sidebar, QComboBox#themeSelector). A plain
        # setStyleSheet here would also paint the dropdown sidebar-blue, hiding its dark text.
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        sidebar.setFixedWidth(210)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 12)
        sidebar_layout.addWidget(self.navigation, 1)
        appearance_label = QLabel("Appearance")
        appearance_label.setObjectName("sidebarLabel")
        sidebar_layout.addWidget(appearance_label)
        theme_row = QHBoxLayout()
        theme_row.setContentsMargins(12, 0, 12, 0)
        theme_row.addWidget(self.theme_selector)
        sidebar_layout.addLayout(theme_row)
        return sidebar

    def run_setup_wizard(self):
        wizard = SetupWizard(self)
        wizard.apply_theme(self.theme_selector.currentText())
        if wizard.exec() == SetupWizard.DialogCode.Accepted:
            self.settings_changed(wizard.unmatched_fields)

    def settings_changed(self, unmatched_fields=()):
        """Reload every page after the wizard saved new settings."""
        self.business_settings_page.load_settings()
        self.sales_data_page.reload()
        self.email_settings_page.load_settings()
        self.dashboard_page.refresh()
        if unmatched_fields:
            self.navigation.setCurrentRow(PAGE_NAMES.index("Sales Data"))
            self.sales_data_page.sales_file_status.setText("Pick the column for each field the setup couldn't match, then save.")

    def page_shown(self, index):
        if self.pages.widget(index) is self.report_history_page:
            self.report_history_page.refresh()

    def change_theme(self, theme):
        config = load_config()
        config["theme"] = theme
        save_config(config)
        self.apply_theme(theme)

    def apply_theme(self, theme):
        self.setStyleSheet(build_stylesheet(theme))
        colors = palette(theme)
        self.business_settings_page.apply_theme(colors)
        self.dashboard_page.apply_theme(colors)

    def closeEvent(self, event):
        # Let a send or connection test finish so Qt doesn't destroy a running thread.
        for task in (self.dashboard_page.send_task, self.email_settings_page.test_task):
            if task is not None and task.isRunning():
                task.wait()
        super().closeEvent(event)


def show_unexpected_error(error_type, error, traceback):
    """Last resort for errors no page caught: say so in a dialog instead of failing silently."""
    sys.__excepthook__(error_type, error, traceback)
    if QApplication.instance() is not None:
        QMessageBox.warning(None, "Daily Sales Reporter", friendly_error(error, "finish that"))


def run_app():
    load_dotenv()
    app = QApplication(sys.argv)
    sys.excepthook = show_unexpected_error

    broken_settings = set_aside_broken_config()
    if broken_settings is not None:
        QMessageBox.warning(
            None,
            "Daily Sales Reporter",
            "Your settings file was damaged, so the app is starting with default settings. "
            f"The old file was kept as {broken_settings.name} in {broken_settings.parent}.",
        )

    config = load_config()
    unmatched_fields = []
    if needs_setup(config):
        wizard = SetupWizard()
        wizard.setStyleSheet(build_stylesheet(config.get("theme", "Light")))
        wizard.apply_theme(config.get("theme", "Light"))
        if wizard.exec() == SetupWizard.DialogCode.Accepted:
            unmatched_fields = wizard.unmatched_fields

    window = SalesReporterWindow()
    window.show()
    if unmatched_fields:
        window.settings_changed(unmatched_fields)
    sys.exit(app.exec())


if __name__ == "__main__":
    run_app()
