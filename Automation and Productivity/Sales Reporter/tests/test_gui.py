
import os
os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest
from PySide6.QtWidgets import QApplication
from app.gui import SalesReporterWindow


def mock_dashboard_data(monkeypatch, reports):
    monkeypatch.setattr("app.gui.load_config", lambda: {"business_name": "Test Business", "sales_file": "sales.csv", "column_mapping": {}, "currency": "KES"})
    monkeypatch.setattr("app.gui.resolve_sales_file_path", lambda path: path)
    monkeypatch.setattr("app.gui.generate_sales_report", lambda *args: reports.pop(0))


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


def test_dashboard_displays_sales_metrics(app, monkeypatch):
    report = {"metrics": {"total_revenue": 5045, "total_transactions": 12, "top_selling_item": "Unga"}, "low_stock": ["Milk", "Sugar", "Cooking Oil"]}
    mock_dashboard_data(monkeypatch, [report])
    window = SalesReporterWindow()

    assert window.metric_labels["revenue"].text() == "KES 5,045.00"
    assert window.metric_labels["transactions"].text() == "12"
    assert window.metric_labels["top_item"].text() == "Unga"
    assert window.metric_labels["low_stock"].text() == "3"
    assert not window.dashboard_error.text()
    window.close()


def test_dashboard_refresh_updates_metrics(app, monkeypatch):
    first_report = {"metrics": {"total_revenue": 1000, "total_transactions": 5, "top_selling_item": "Rice"}, "low_stock": []}
    second_report = {"metrics": {"total_revenue": 2500, "total_transactions": 10, "top_selling_item": "Unga"}, "low_stock": ["Milk"]}
    mock_dashboard_data(monkeypatch, [first_report, second_report])
    window = SalesReporterWindow()

    window.refresh_dashboard()

    assert window.metric_labels["revenue"].text() == "KES 2,500.00"
    assert window.metric_labels["transactions"].text() == "10"
    assert window.metric_labels["top_item"].text() == "Unga"
    assert window.metric_labels["low_stock"].text() == "1"
    window.close()


def test_dashboard_handles_reporting_error(app, monkeypatch):
    monkeypatch.setattr("app.gui.load_config", lambda: {"business_name": "Test Business", "sales_file": "sales.csv", "column_mapping": {}, "currency": "KES"})
    monkeypatch.setattr("app.gui.resolve_sales_file_path", lambda path: path)
    monkeypatch.setattr("app.gui.generate_sales_report", lambda *args: (_ for _ in ()).throw(FileNotFoundError("Sales file missing")))
    window = SalesReporterWindow()

    assert all(label.text() == "—" for label in window.metric_labels.values())
    assert "Sales file missing" in window.dashboard_error.text()
    window.close()

