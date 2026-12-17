from datetime import datetime

import pytest
from PySide6.QtWidgets import QApplication

from app import history
from app.gui import SalesReporterWindow
from app.pages.report_history import ReportHistoryPage


METRICS = {"total_revenue": 5045, "total_transactions": 12, "top_selling_item": "Unga"}


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def add_reports():
    history.record_report(history.SENT, period="16 December 2026", recipients=["owner@example.com"], currency="KES",
                          metrics=METRICS, low_stock_count=3, subject="Daily Sales Report - 16 December 2026",
                          html="<h2>Daily Sales Report</h2><p>Unga</p>", sent_at=datetime(2026, 12, 16, 8, 0))
    history.record_report(history.FAILED, period="17 December 2026", recipients=["owner@example.com"], currency="KES",
                          metrics=METRICS, error="Login failed. Check the email address and App Password.",
                          sent_at=datetime(2026, 12, 17, 8, 0))


def cell(page, row, column):
    return page.table.item(row, column).text()


def test_empty_history_explains_how_to_start(app):
    page = ReportHistoryPage()

    assert page.table.rowCount() == 0
    assert page.status.text() == "No reports yet. Use Send Report Now on the Dashboard."
    assert not page.open_button.isEnabled()


def test_history_lists_reports_newest_first(app):
    add_reports()
    page = ReportHistoryPage()

    assert page.table.rowCount() == 2
    assert cell(page, 0, 0) == "17 Dec 2026, 08:00"
    assert cell(page, 0, 1) == "Failed"
    assert page.table.item(0, 1).toolTip() == "Login failed. Check the email address and App Password."
    assert cell(page, 1, 1) == "Sent"
    assert cell(page, 1, 3) == "KES 5,045.00"
    assert cell(page, 1, 5) == "Unga"
    assert cell(page, 1, 6) == "3"
    assert page.status.text() == "2 reports."


def test_history_filter(app):
    add_reports()
    page = ReportHistoryPage()

    page.filter_selector.setCurrentText("Sent")
    assert page.table.rowCount() == 1
    assert cell(page, 0, 1) == "Sent"

    page.filter_selector.setCurrentText("Failed")
    assert page.table.rowCount() == 1
    assert cell(page, 0, 1) == "Failed"


def test_open_report_shows_saved_email(app):
    add_reports()
    page = ReportHistoryPage()
    page.table.selectRow(1)
    assert page.open_button.isEnabled()

    page.open_selected()

    assert page.viewer.windowTitle() == "Daily Sales Report - 16 December 2026"
    assert "Unga" in page.viewer.browser.toPlainText()
    page.viewer.close()


def test_window_refreshes_history_when_page_opens(app):
    window = SalesReporterWindow()
    assert window.report_history_page.table.rowCount() == 0

    add_reports()
    window.navigation.setCurrentRow(4)

    assert window.pages.currentWidget() is window.report_history_page
    assert window.report_history_page.table.rowCount() == 2
    window.close()


def test_history_refreshes_after_send_report_now(app, monkeypatch):
    def fake_send(config, **kwargs):
        history.record_report(history.SENT, metrics=METRICS, recipients=["owner@example.com"])
        return ["owner@example.com"]

    monkeypatch.setattr("app.pages.dashboard.send_report_now", fake_send)
    window = SalesReporterWindow()

    window.dashboard_page.send_report()
    assert window.dashboard_page.send_task.wait(5000)
    for _ in range(3):
        QApplication.processEvents()

    assert window.report_history_page.table.rowCount() == 1
    window.close()
