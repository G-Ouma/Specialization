from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from app import support
from app.pages.help_page import HelpPage
from app.version import __version__


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def test_help_page_shows_the_version_and_licence(app):
    page = HelpPage()
    assert f"version {__version__}" in page.about_label.text()
    assert "Licence:" in page.about_label.text()


def test_contact_lines_fall_back_until_the_seller_fills_them_in(monkeypatch):
    monkeypatch.setattr(support, "SUPPORT_PHONE", "")
    monkeypatch.setattr(support, "SUPPORT_EMAIL", "")
    assert support.contact_lines() == ["Contact the person or shop that sold you this copy."]

    monkeypatch.setattr(support, "SUPPORT_PHONE", "+254 700 000 000")
    monkeypatch.setattr(support, "SUPPORT_EMAIL", "help@example.com")
    assert support.contact_lines() == ["Phone / WhatsApp: +254 700 000 000", "Email: help@example.com"]


def test_folder_buttons_open_the_log_and_data_folders(app, monkeypatch, tmp_path):
    opened = []
    monkeypatch.setattr("app.pages.help_page.QDesktopServices.openUrl", lambda url: opened.append(Path(url.toLocalFile())) or True)
    monkeypatch.setattr("app.logs.LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr("app.config.DATA_DIR", tmp_path)
    page = HelpPage()

    page.log_button.click()
    page.data_button.click()

    assert opened == [tmp_path / "logs", tmp_path]
    assert (tmp_path / "logs").is_dir()


def test_help_page_has_the_gmail_app_password_steps(app):
    page = HelpPage()
    texts = " ".join(label.text() for label in page.findChildren(type(page.about_label)))
    assert "Gmail App Password, step by step" in texts
    assert "myaccount.google.com/apppasswords" in texts
    assert "2-Step Verification" in texts


def test_email_settings_guide_link_opens_help_at_the_steps(app):
    from app.gui import PAGE_NAMES, SalesReporterWindow

    window = SalesReporterWindow(tray_available=False)
    window.email_settings_page.app_password_guide_button.click()
    assert window.navigation.currentRow() == PAGE_NAMES.index("Help")
    window.close()


def test_wizard_can_show_the_app_password_steps(app):
    from app.setup_wizard import SetupWizard

    wizard = SetupWizard()
    wizard.show()
    assert not wizard.app_password_steps.isVisible()
    wizard.steps_toggle.click()
    assert "Create" in wizard.app_password_steps.text()
    assert wizard.steps_toggle.text() == "Hide the steps"
    wizard.close()
