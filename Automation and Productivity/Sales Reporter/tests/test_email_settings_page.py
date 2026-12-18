import smtplib
import threading

import pytest
from PySide6.QtWidgets import QApplication

from app import config
from app.pages import dashboard, email_settings as email_settings_page
from app.credentials import SERVICE_NAME, save_password
from app.pages.email_settings import EmailSettingsPage
from app.gui import SalesReporterWindow


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def finish(task):
    """Wait for a background task, then deliver its queued signals."""
    assert task.wait(5000)
    for _ in range(3):
        QApplication.processEvents()


def fill_valid_settings(page):
    page.sender_input.setText("shop@gmail.com")
    page.recipient_input.setText("owner@example.com; manager@example.com")
    page.host_input.setText("smtp.gmail.com")


def test_page_loads_saved_settings(app):
    settings = config.load_config()
    settings.update(sender_email="shop@gmail.com", recipient_email="owner@example.com", smtp_host="mail.example.com", smtp_port=465, smtp_security="SSL", smtp_username="login")
    config.save_config(settings)

    page = EmailSettingsPage()

    assert page.sender_input.text() == "shop@gmail.com"
    assert page.recipient_input.text() == "owner@example.com"
    assert page.host_input.text() == "mail.example.com"
    assert page.port_input.value() == 465
    assert page.security_input.currentText() == "SSL"
    assert page.username_input.text() == "login"
    assert page.password_input.text() == ""
    assert page.password_input.placeholderText() == "Paste your App Password"


def test_save_stores_settings_and_password_in_keyring(app, fake_keyring):
    page = EmailSettingsPage()
    fill_valid_settings(page)
    page.password_input.setText("abcd efgh ijkl mnop")

    page.save_settings()

    saved = config.load_config()
    assert saved["sender_email"] == "shop@gmail.com"
    assert saved["recipient_email"] == "owner@example.com, manager@example.com"
    assert "abcd" not in str(saved)
    assert fake_keyring[(SERVICE_NAME, "shop@gmail.com")] == "abcd efgh ijkl mnop"
    assert page.password_input.text() == ""
    assert "password is saved" in page.password_input.placeholderText()
    assert page.status.text() == "Email settings saved."


def test_save_without_new_password_keeps_saved_one(app, fake_keyring):
    save_password("shop@gmail.com", "old-password")
    page = EmailSettingsPage()
    fill_valid_settings(page)

    page.save_settings()

    assert fake_keyring[(SERVICE_NAME, "shop@gmail.com")] == "old-password"


def test_save_rejects_invalid_emails(app):
    page = EmailSettingsPage()
    page.sender_input.setText("not-an-email")
    page.recipient_input.setText("owner@example.com, oops")
    page.host_input.setText("smtp.gmail.com")

    page.save_settings()

    assert "Enter a valid sender email." in page.status.text()
    assert "Not a valid email: oops." in page.status.text()
    assert config.load_config()["sender_email"] == ""


def test_switching_security_updates_default_port(app):
    page = EmailSettingsPage()
    page.security_input.setCurrentText("SSL")
    assert page.port_input.value() == 465
    page.security_input.setCurrentText("STARTTLS")
    assert page.port_input.value() == 587

    page.port_input.setValue(2525)
    page.security_input.setCurrentText("SSL")
    assert page.port_input.value() == 2525


def test_connection_test_runs_in_background_and_reports_success(app, monkeypatch):
    calls = []

    def fake_test(host, port, security, username, password):
        calls.append((host, port, security, username, password, threading.current_thread() is threading.main_thread()))

    monkeypatch.setattr(email_settings_page, "test_smtp_connection", fake_test)
    page = EmailSettingsPage()
    fill_valid_settings(page)
    page.password_input.setText("typed-password")

    page.test_connection()
    assert not page.test_button.isEnabled()
    finish(page.test_task)

    assert calls == [("smtp.gmail.com", 587, "STARTTLS", "shop@gmail.com", "typed-password", False)]
    assert page.status.text() == "Connection works. Logged in as shop@gmail.com."
    assert page.test_button.isEnabled()


def test_connection_test_uses_saved_password(app, monkeypatch):
    calls = []
    monkeypatch.setattr(email_settings_page, "test_smtp_connection", lambda *args: calls.append(args))
    save_password("shop@gmail.com", "saved-password")
    page = EmailSettingsPage()
    fill_valid_settings(page)

    page.test_connection()
    finish(page.test_task)

    assert calls[0][4] == "saved-password"


def test_connection_test_shows_friendly_error(app, monkeypatch):
    def fail(*args):
        raise smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted")

    monkeypatch.setattr(email_settings_page, "test_smtp_connection", fail)
    page = EmailSettingsPage()
    fill_valid_settings(page)
    page.password_input.setText("wrong")

    page.test_connection()
    finish(page.test_task)

    assert page.status.text() == "Login failed. Check the email address and App Password."


def test_connection_test_needs_a_password(app):
    page = EmailSettingsPage()
    fill_valid_settings(page)

    page.test_connection()

    assert page.test_task is None
    assert page.status.text() == "Enter your App Password first."


def test_window_shows_email_settings_page(app):
    window = SalesReporterWindow()
    window.navigation.setCurrentRow(3)
    assert window.pages.currentWidget().widget() is window.email_settings_page
    window.close()


def test_email_settings_fields_keep_their_height_in_a_small_window(app):
    # The page scrolls instead of squashing its fields when the window is short.
    window = SalesReporterWindow(tray_available=False)
    window.navigation.setCurrentRow(3)
    window.resize(1000, 650)
    window.show()
    QApplication.processEvents()
    page = window.email_settings_page
    for field in (page.sender_input, page.sender_name_input, page.host_input, page.port_input, page.security_input, page.password_input):
        assert field.height() >= field.sizeHint().height()
    window.close()


def test_send_report_now_runs_in_background(app, monkeypatch):
    threads = []

    def fake_send(config, **kwargs):
        threads.append(threading.current_thread() is threading.main_thread())
        return ["owner@example.com", "manager@example.com"]

    monkeypatch.setattr(dashboard, "send_report_now", fake_send)
    window = SalesReporterWindow()

    window.dashboard_page.send_report()
    assert not window.dashboard_page.send_report_button.isEnabled()
    assert window.dashboard_page.send_status.text() == "Sending report..."
    finish(window.dashboard_page.send_task)

    assert threads == [False]
    assert window.dashboard_page.send_status.text() == "Report sent to owner@example.com, manager@example.com."
    assert window.dashboard_page.send_report_button.isEnabled()
    window.close()


def test_send_report_now_shows_setup_errors(app, monkeypatch):
    def fail(config, **kwargs):
        raise ValueError("Invalid sender email.")

    monkeypatch.setattr(dashboard, "send_report_now", fail)
    window = SalesReporterWindow()

    window.dashboard_page.send_report()
    finish(window.dashboard_page.send_task)

    assert window.dashboard_page.send_status.text() == "Report not sent.\nInvalid sender email.\nCheck the Email Settings and Sales Data pages."
    window.close()


def test_send_report_now_explains_connection_errors(app, monkeypatch):
    def fail(config, **kwargs):
        raise ConnectionRefusedError()

    monkeypatch.setattr(dashboard, "send_report_now", fail)
    window = SalesReporterWindow()

    window.dashboard_page.send_report()
    finish(window.dashboard_page.send_task)

    assert "Could not connect to smtp.gmail.com:587" in window.dashboard_page.send_status.text()
    window.close()


def test_sender_name_defaults_to_business_name_reports(app):
    page = EmailSettingsPage()
    assert page.sender_name_input.text() == ""
    assert page.sender_name_input.placeholderText() == "My Business Reports (default)"


def test_sender_name_is_saved_and_tidied(app):
    page = EmailSettingsPage()
    fill_valid_settings(page)
    page.sender_name_input.setText("  Oludhe   Retail  ")

    page.save_settings()

    assert config.load_config()["sender_name"] == "Oludhe Retail"


def test_sender_name_placeholder_follows_business_name(app):
    window = SalesReporterWindow(tray_available=False)
    window.business_settings_page.business_name_input.setText("Mama Mboga Shop")
    window.business_settings_page.save_settings()
    assert window.email_settings_page.sender_name_input.placeholderText() == "Mama Mboga Shop Reports (default)"


def test_schedule_warns_when_the_period_needs_a_date_column(app):
    settings = config.load_config()
    settings["date_column"] = ""
    config.save_config(settings)
    page = EmailSettingsPage()
    page.schedule_enabled_input.setChecked(True)
    page.schedule_period_input.setCurrentText("Yesterday")
    assert page.date_warning.isVisibleTo(page)
    assert "no date column" in page.date_warning.text()

    page.schedule_period_input.setCurrentText("All data")
    assert not page.date_warning.isVisibleTo(page)

    page.schedule_period_input.setCurrentText("Today")
    page.daily_contents_input.setCurrentIndex(page.daily_contents_input.findData("todo"))
    assert not page.date_warning.isVisibleTo(page)  # a to-do email has no period

    settings["date_column"] = "Date"
    config.save_config(settings)
    page.daily_contents_input.setCurrentIndex(page.daily_contents_input.findData("report"))
    assert not page.date_warning.isVisibleTo(page)
