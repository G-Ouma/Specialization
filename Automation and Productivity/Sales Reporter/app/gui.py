import logging
import sys
from datetime import datetime

from dotenv import load_dotenv
from PySide6.QtCore import Qt, QRect, QSize
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QSystemTrayIcon, QMessageBox, QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QStackedWidget, QFrame, QComboBox, QScrollArea, QStyle, QStyledItemDelegate, QStyleOptionViewItem

from app.config import load_config, needs_setup, save_config, set_aside_broken_config
from app.errors import friendly_error
from app.logs import log_unhandled, setup_logging
from app.pages.business_settings import BusinessSettingsPage
from app.pages.dashboard import DashboardPage
from app.pages.email_settings import EmailSettingsPage
from app.pages.help_page import HelpPage
from app.pages.licence_page import LicencePage
from app.pages.todo_page import TodoPage
from app.pages.report_history import ReportHistoryPage
from app.pages.sales_data import SalesDataPage
from app.scheduler import ReportScheduler, describe_next_send
from app.setup_wizard import SetupWizard
from app.single_instance import SingleInstance
from app.version import __version__
from app.theme import ASSETS, build_stylesheet, palette
from app.tray import TrayIcon, app_icon

BACKGROUND_FLAG = "--background"
NAV_ICON_SIZE = 20

SIDEBAR_WIDTH = 210
SIDEBAR_COLLAPSED_WIDTH = 64
PAGE_ICONS = ["nav-dashboard.svg", "nav-business.svg", "nav-sales.svg", "nav-email.svg", "nav-history.svg", "nav-todo.svg", "nav-licence.svg", "nav-help.svg"]

PAGE_NAMES = ["Dashboard", "Business Settings", "Sales Data", "Email Settings", "Report History", "To-do List", "Licence", "Help"]


def scrollable(page):
    """Wrap a page so it scrolls instead of cutting off content on small windows."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setWidget(page)
    return area


class NavigationDelegate(QStyledItemDelegate):
    """Draws each page icon centred under the hamburger button, whatever the Windows style's own margins.

    The style still paints the row (hover, selected colour, page name); only the icon is placed here.
    `icon_left` returns the x, in the list's own coordinates, where the icon starts.
    """

    def __init__(self, icon_left, parent=None):
        super().__init__(parent)
        self.icon_left = icon_left

    def paint(self, painter, option, index):
        row = QStyleOptionViewItem(option)
        self.initStyleOption(row, index)
        icon = QIcon(row.icon)  # a copy: the next line would otherwise empty it too
        row.icon = QIcon()
        row.features &= ~QStyleOptionViewItem.ViewItemFeature.HasDecoration
        style = row.widget.style() if row.widget else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, row, painter, row.widget)
        size = NAV_ICON_SIZE
        target = QRect(self.icon_left(), option.rect.top() + (option.rect.height() - size) // 2, size, size)
        icon.paint(painter, target, Qt.AlignmentFlag.AlignCenter)  # white on navy and on the blue pick alike


class SalesReporterWindow(QMainWindow):
    """The main window: a sidebar on the left and one page at a time on the right."""

    def __init__(self, tray_available=None):
        super().__init__()
        self.setWindowTitle("Daily Sales Reporter")
        self.setWindowIcon(app_icon())
        self.setMinimumSize(1000, 650)
        self.quitting = False
        self.tray_hint_shown = False

        self.dashboard_page = DashboardPage()
        self.business_settings_page = BusinessSettingsPage()
        self.sales_data_page = SalesDataPage()
        self.email_settings_page = EmailSettingsPage()
        self.report_history_page = ReportHistoryPage()
        self.todo_page = TodoPage()
        self.licence_page = LicencePage()
        self.help_page = HelpPage()

        self.business_settings_page.settings_saved.connect(self.dashboard_page.refresh)
        self.business_settings_page.settings_saved.connect(self.email_settings_page.refresh_sender_name_placeholder)
        self.sales_data_page.settings_saved.connect(self.dashboard_page.refresh)
        self.dashboard_page.report_finished.connect(self.report_history_page.refresh)
        self.business_settings_page.setup_requested.connect(self.run_setup_wizard)
        self.email_settings_page.app_password_help_requested.connect(self.show_app_password_guide)

        self.pages = QStackedWidget()
        for page in (scrollable(self.dashboard_page), self.business_settings_page, scrollable(self.sales_data_page), scrollable(self.email_settings_page), self.report_history_page, self.todo_page, scrollable(self.licence_page), scrollable(self.help_page)):
            self.pages.addWidget(page)

        self.navigation = QListWidget()
        self.navigation.setIconSize(QSize(NAV_ICON_SIZE, NAV_ICON_SIZE))
        self.navigation.setItemDelegate(NavigationDelegate(self.navigation_icon_left, self.navigation))
        # The list never needs to scroll sideways; without this a scrollbar shows when the sidebar is collapsed.
        self.navigation.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.navigation.setTextElideMode(Qt.TextElideMode.ElideNone)
        for name, icon_file in zip(PAGE_NAMES, PAGE_ICONS):
            item = QListWidgetItem(QIcon(str(ASSETS / icon_file)), name)
            item.setToolTip(name)
            self.navigation.addItem(item)
        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.pages.currentChanged.connect(self.page_shown)
        self.navigation.setCurrentRow(0)

        theme = load_config().get("theme", "Light")
        self.theme_selector = QComboBox()
        self.theme_selector.setObjectName("themeSelector")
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

        if tray_available is None:
            tray_available = QSystemTrayIcon.isSystemTrayAvailable()
        self.tray = self.create_tray() if tray_available else None
        self.email_settings_page.settings_saved.connect(self.update_schedule_status)
        self.licence_page.licence_changed.connect(self.update_licence_label)
        self.set_sidebar_collapsed(bool(load_config().get("sidebar_collapsed", False)))

        self.scheduler = ReportScheduler(self)
        self.scheduler.sending.connect(self.scheduled_report_sending)
        self.scheduler.report_sent.connect(self.scheduled_report_sent)
        self.scheduler.report_failed.connect(self.scheduled_report_failed)
        self.scheduler.timer.timeout.connect(self.update_schedule_status)
        self.update_schedule_status()

    def show_app_password_guide(self):
        """Open Help, scrolled to the Gmail App Password steps."""
        self.navigation.setCurrentRow(PAGE_NAMES.index("Help"))
        help_area = self.pages.widget(PAGE_NAMES.index("Help"))
        help_area.ensureWidgetVisible(self.help_page.app_password_section, 0, 40)

    def show_licence_page(self):
        self.navigation.setCurrentRow(PAGE_NAMES.index("Licence"))

    def update_licence_label(self):
        try:
            text = self.licence_page.refresh().short_text()
        except Exception:
            text = ""
        self.licence_label.setText(text)
        self.licence_label.setVisible(bool(text) and not getattr(self, "sidebar_collapsed", False))

    def create_tray(self):
        tray = TrayIcon(self)
        tray.open_requested.connect(self.show_from_tray)
        tray.send_requested.connect(self.send_from_tray)
        tray.quit_requested.connect(self.quit_from_tray)
        tray.show()
        return tray

    def schedule_enabled(self):
        try:
            return bool(load_config().get("schedule_enabled"))
        except Exception:
            return False

    def update_schedule_status(self, text=None):
        if text is None:
            try:
                text = describe_next_send(load_config(), datetime.now())
            except Exception:
                return
        if self.tray is not None:
            self.tray.set_status(text)

    def scheduled_report_sending(self):
        self.update_schedule_status("Sending today's report...")

    def scheduled_report_sent(self, recipients):
        self.report_history_page.refresh()
        self.update_schedule_status()
        if self.tray is None:
            return
        if recipients:
            self.tray.notify("Daily email sent", f"Sent to {', '.join(recipients)}.")
        else:
            self.tray.notify("Nothing sent today", "Your to-do list is empty, so there was nothing to send.")

    def scheduled_report_failed(self, message):
        self.report_history_page.refresh()
        self.update_schedule_status(f"Daily report not sent. {message}")
        if self.tray is not None:
            self.tray.notify("Daily report not sent", message, error=True)

    def show_from_tray(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def send_from_tray(self):
        self.show_from_tray()
        self.navigation.setCurrentRow(PAGE_NAMES.index("Dashboard"))
        self.dashboard_page.send_report()

    def quit_from_tray(self):
        self.quitting = True
        self.close()

    def create_sidebar(self):
        # Colours live in the theme stylesheet (QWidget#sidebar, QComboBox#themeSelector). A plain
        # setStyleSheet here would also paint the dropdown sidebar-blue, hiding its dark text.
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        sidebar.setFixedWidth(SIDEBAR_WIDTH)
        self.sidebar = sidebar
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 12, 0, 12)

        header = QHBoxLayout()
        header.setContentsMargins(14, 0, 12, 0)
        header.setSpacing(8)
        self.sidebar_toggle = QPushButton()
        self.sidebar_toggle.setObjectName("sidebarToggle")
        self.sidebar_toggle.setIcon(QIcon(str(ASSETS / "nav-menu.svg")))
        self.sidebar_toggle.setIconSize(QSize(22, 22))
        self.sidebar_toggle.setFixedSize(36, 36)
        self.sidebar_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sidebar_toggle.clicked.connect(self.toggle_sidebar)
        header.addWidget(self.sidebar_toggle)
        self.sidebar_title = QLabel("Sales Reporter")
        self.sidebar_title.setObjectName("sidebarTitle")
        header.addWidget(self.sidebar_title, 1)
        sidebar_layout.addLayout(header)

        sidebar_layout.addWidget(self.navigation, 1)
        self.licence_label = QPushButton()
        self.licence_label.setObjectName("sidebarLicence")
        self.licence_label.setFlat(True)
        self.licence_label.clicked.connect(self.show_licence_page)
        sidebar_layout.addWidget(self.licence_label)
        appearance_label = QLabel("Appearance")
        appearance_label.setObjectName("sidebarLabel")
        self.appearance_label = appearance_label
        sidebar_layout.addWidget(appearance_label)
        theme_row = QHBoxLayout()
        theme_row.setContentsMargins(12, 0, 12, 0)
        theme_row.addWidget(self.theme_selector)
        sidebar_layout.addLayout(theme_row)
        return sidebar

    def navigation_icon_left(self):
        """Where a page icon starts, as an x in the page list, so it sits centred under the hamburger."""
        toggle_left = self.navigation.viewport().mapFrom(self.sidebar, self.sidebar_toggle.mapTo(self.sidebar, self.sidebar_toggle.rect().topLeft())).x()
        return toggle_left + (self.sidebar_toggle.width() - NAV_ICON_SIZE) // 2

    def toggle_sidebar(self):
        self.set_sidebar_collapsed(not self.sidebar_collapsed)
        try:
            config = load_config()
            config["sidebar_collapsed"] = self.sidebar_collapsed
            save_config(config)
        except Exception:
            pass  # only a preference: never block the click on a settings problem

    def set_sidebar_collapsed(self, collapsed):
        """Collapsed: a narrow strip of page icons, with the names as tooltips."""
        self.sidebar_collapsed = collapsed
        self.sidebar.setFixedWidth(SIDEBAR_COLLAPSED_WIDTH if collapsed else SIDEBAR_WIDTH)
        self.navigation.setProperty("collapsed", collapsed)
        self.navigation.style().unpolish(self.navigation)
        self.navigation.style().polish(self.navigation)
        for row, name in enumerate(PAGE_NAMES):
            self.navigation.item(row).setText("" if collapsed else name)
        for widget in (self.sidebar_title, self.appearance_label, self.theme_selector):
            widget.setVisible(not collapsed)
        self.sidebar_toggle.setToolTip("Show page names" if collapsed else "Hide page names")
        self.update_licence_label()

    def run_setup_wizard(self):
        wizard = SetupWizard(self)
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
        elif index == PAGE_NAMES.index("Help"):
            self.help_page.refresh()
        elif index == PAGE_NAMES.index("Email Settings"):
            self.email_settings_page.refresh_date_warning()  # the date column may have changed on Sales Data

    def change_theme(self, theme):
        config = load_config()
        config["theme"] = theme
        save_config(config)
        self.apply_theme(theme)

    def apply_theme(self, theme):
        # Set on the whole app, not just this window, so dropdown lists and dialogs (separate
        # windows as far as Qt is concerned) get the same look on Windows too.
        QApplication.instance().setStyleSheet(build_stylesheet(theme))
        self.dashboard_page.apply_theme(palette(theme))

    def closeEvent(self, event):
        # With the daily report on, closing the window only hides it so the report can still go out.
        if self.tray is not None and not self.quitting and self.schedule_enabled():
            event.ignore()
            self.hide()
            if not self.tray_hint_shown:
                self.tray_hint_shown = True
                self.tray.notify("Still running", "Sales Reporter keeps running in the tray to send your daily report. Right-click the icon and choose Quit to stop it.")
            return

        self.scheduler.stop()
        # Let a send or connection test finish so Qt doesn't destroy a running thread.
        for task in (self.dashboard_page.send_task, self.email_settings_page.test_task, self.todo_page.send_task, self.scheduler.task):
            if task is not None and task.isRunning():
                task.wait()
        if self.tray is not None:
            self.tray.hide()
        super().closeEvent(event)
        if self.tray is not None:
            # The app is set not to quit when its window closes (it may be hiding in the tray), so quit here.
            QApplication.quit()


def show_unexpected_error(error_type, error, traceback):
    """Last resort for errors no page caught: log it and say so in a dialog instead of failing silently."""
    log_unhandled(error_type, error, traceback)
    sys.__excepthook__(error_type, error, traceback)
    if QApplication.instance() is not None:
        QMessageBox.warning(None, "Daily Sales Reporter", friendly_error(error, "finish that"))


def starts_hidden(args, window, unmatched_fields=()):
    """Started at sign-in with --background: stay in the tray unless there's a reason to show the window."""
    return BACKGROUND_FLAG in args and window.tray is not None and window.schedule_enabled() and not unmatched_fields


def set_windows_app_id():
    """Group the window, tray notifications and taskbar button under the app's own icon on Windows."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SalesReporter.DailySalesReporter")


def run_app():
    load_dotenv()
    setup_logging()
    set_windows_app_id()
    app = QApplication(sys.argv)
    app.setApplicationName("Daily Sales Reporter")
    app.setApplicationVersion(__version__)

    single_instance = SingleInstance()
    if not single_instance.claim():
        logging.getLogger(__name__).info("Already running: asked the open copy to show itself")
        return
    logging.getLogger(__name__).info("App started (version %s)", __version__)
    sys.excepthook = show_unexpected_error

    broken_settings = set_aside_broken_config()
    if broken_settings is not None:
        logging.getLogger(__name__).warning("Settings file was damaged, set aside as %s", broken_settings.name)
        QMessageBox.warning(
            None,
            "Daily Sales Reporter",
            "Your settings file was damaged, so the app is starting with default settings. "
            f"The old file was kept as {broken_settings.name} in {broken_settings.parent}.",
        )

    config = load_config()
    unmatched_fields = []
    if needs_setup(config):
        app.setStyleSheet(build_stylesheet(config.get("theme", "Light")))
        wizard = SetupWizard()
        if wizard.exec() == SetupWizard.DialogCode.Accepted:
            unmatched_fields = wizard.unmatched_fields

    window = SalesReporterWindow()
    app.setWindowIcon(app_icon())
    app.setQuitOnLastWindowClosed(window.tray is None)
    single_instance.show_requested.connect(window.show_from_tray)
    window.scheduler.start()
    if not starts_hidden(sys.argv[1:], window, unmatched_fields):
        window.show()
    if unmatched_fields:
        window.settings_changed(unmatched_fields)
    sys.exit(app.exec())


if __name__ == "__main__":
    run_app()
