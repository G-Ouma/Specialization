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
