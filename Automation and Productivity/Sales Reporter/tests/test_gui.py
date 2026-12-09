
import os
os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest
from PySide6.QtWidgets import QApplication
from app.gui import SalesReporterWindow


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance() or QApplication([])
    yield application


def test_window_initializes(app):
    window = SalesReporterWindow()
    assert window.windowTitle() == "Daily Sales Reporter"
    assert window.minimumWidth() == 1000
    assert window.minimumHeight() == 650
    window.close()


def test_navigation_contains_all_sections(app):
    window = SalesReporterWindow()
    assert [window.navigation.item(i).text() for i in range(window.navigation.count())] == [
        "Dashboard", "Business Settings", "Sales Data", "Email Settings", "Report History"
    ]
    window.close()


def test_navigation_switches_pages(app):
    window = SalesReporterWindow()
    window.navigation.setCurrentRow(2)
    assert window.pages.currentIndex() == 2
    window.close()
