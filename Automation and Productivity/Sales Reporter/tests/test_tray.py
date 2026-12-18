import pytest
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from app import gui
from app.config import load_config, save_config
from app.gui import SalesReporterWindow
from app.pages.email_settings import EmailSettingsPage
from app.tray import TrayIcon


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def no_quit(monkeypatch):
    calls = []
    monkeypatch.setattr(gui.QApplication, "quit", lambda: calls.append(True))
    return calls


def set_schedule(enabled):
    config = load_config()
    config["schedule_enabled"] = enabled
    save_config(config)


def close(window):
    event = QCloseEvent()
    window.closeEvent(event)
    return event


def test_closing_hides_to_tray_when_the_daily_report_is_on(app, no_quit):
    set_schedule(True)
    window = SalesReporterWindow(tray_available=True)
    notes = []
    window.tray.notify = lambda *args, **kwargs: notes.append(args)
    window.show()

    event = close(window)

    assert not event.isAccepted()
    assert not window.isVisible()
    assert no_quit == []
    assert notes and notes[0][0] == "Still running"

    close(window)
    assert len(notes) == 1  # the hint is shown once


def test_closing_quits_when_the_daily_report_is_off(app, no_quit):
    set_schedule(False)
    window = SalesReporterWindow(tray_available=True)

    event = close(window)

    assert event.isAccepted()
    assert no_quit == [True]


def test_quit_from_tray_closes_even_with_the_schedule_on(app, no_quit):
    set_schedule(True)
    window = SalesReporterWindow(tray_available=True)
    window.show()

    window.quit_from_tray()

    assert window.quitting
    assert no_quit == [True]


def test_no_tray_means_a_normal_close(app, no_quit):
    set_schedule(True)
    window = SalesReporterWindow(tray_available=False)

    assert window.tray is None
    assert close(window).isAccepted()
    assert no_quit == []


def test_tray_open_and_send_actions(app, no_quit, monkeypatch):
    window = SalesReporterWindow(tray_available=True)
    sent = []
    monkeypatch.setattr(window.dashboard_page, "send_report", lambda: sent.append(True))
    window.navigation.setCurrentRow(gui.PAGE_NAMES.index("Report History"))

    window.tray.send_action.trigger()

    assert window.isVisible()
    assert sent == [True]
    assert window.navigation.currentRow() == gui.PAGE_NAMES.index("Dashboard")
    window.hide()
    window.tray.on_activated(QSystemTrayIcon.ActivationReason.Trigger)
    assert window.isVisible()
    window.hide()


def test_tray_tooltip_shows_the_next_send(app):
    set_schedule(False)
    window = SalesReporterWindow(tray_available=True)
    assert "Automatic daily report is off." in window.tray.toolTip()

    window.scheduled_report_failed("Login failed. Trying again in 30 minutes.")
    assert "Daily report not sent. Login failed" in window.tray.toolTip()


def test_tray_menu_has_open_send_and_quit(app):
    tray = TrayIcon()
    labels = [action.text() for action in tray.contextMenu().actions() if action.text()]
    assert labels == ["Open Sales Reporter", "Send Report Now", "Quit"]
    assert not tray.icon().isNull()


def test_email_settings_saves_the_daily_schedule(app):
    page = EmailSettingsPage()
    page.sender_input.setText("shop@gmail.com")
    page.recipient_input.setText("owner@example.com")
    page.host_input.setText("smtp.gmail.com")
    assert not page.schedule_time_input.isEnabled()
    saved = []
    page.settings_saved.connect(lambda: saved.append(True))

    page.schedule_enabled_input.setChecked(True)
    page.schedule_time_input.setCurrentText("07:30")
    page.schedule_period_input.setCurrentText("Today")
    page.save_settings()

    config = load_config()
    assert config["schedule_enabled"] is True
    assert config["schedule_time"] == "07:30"
    assert config["schedule_period"] == "Today"
    assert saved == [True]
    assert page.schedule_time_input.isEnabled()
    assert "07:30" in page.schedule_status.text()


def test_email_settings_loads_the_saved_schedule(app):
    config = load_config()
    config.update({"schedule_enabled": True, "schedule_time": "18:00", "schedule_period": "This week"})
    save_config(config)

    page = EmailSettingsPage()

    assert page.schedule_enabled_input.isChecked()
    assert page.schedule_time_input.currentText() == "18:00"
    assert page.schedule_period_input.currentText() == "This week"


def test_new_installs_have_the_daily_report_off():
    config = load_config()
    assert config["schedule_enabled"] is False
    assert config["schedule_time"] == "08:00"


def test_background_flag_starts_in_the_tray_only_when_it_makes_sense(app):
    set_schedule(True)
    with_tray = SalesReporterWindow(tray_available=True)
    without_tray = SalesReporterWindow(tray_available=False)

    assert gui.starts_hidden(["--background"], with_tray)
    assert not gui.starts_hidden([], with_tray)
    assert not gui.starts_hidden(["--background"], without_tray)
    assert not gui.starts_hidden(["--background"], with_tray, ["price"])
    set_schedule(False)
    assert not gui.starts_hidden(["--background"], with_tray)
