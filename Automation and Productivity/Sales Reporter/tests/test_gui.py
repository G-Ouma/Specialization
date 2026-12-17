import io

import pandas as pd
import pytest
from PySide6.QtCore import QDate
from PySide6.QtWidgets import QApplication
from app import config
from app.gui import SalesReporterWindow


def mock_dashboard_data(monkeypatch, reports):
    monkeypatch.setattr("app.gui.load_config", lambda: {"business_name": "Test Business", "sales_file": "sales.csv", "column_mapping": {}, "currency": "KES"})
    monkeypatch.setattr("app.gui.resolve_sales_file_path", lambda path: path)
    monkeypatch.setattr("app.gui.generate_sales_report", lambda *args, **kwargs: reports.pop(0))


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
    monkeypatch.setattr("app.gui.generate_sales_report", lambda *args, **kwargs: (_ for _ in ()).throw(FileNotFoundError("Sales file missing")))
    window = SalesReporterWindow()

    assert all(label.text() == "—" for label in window.metric_labels.values())
    assert "Sales file missing" in window.dashboard_error.text()
    window.close()



CUSTOM_CSV = (
    "Receipt,Product,Qty,Unit Price,In Stock,Reorder At\n"
    "R1,Unga,3,180,12,10\n"
    "R2,Milk,2,70,8,10\n"
)
CUSTOM_MAPPING = {
    "transaction_id": "Receipt",
    "item_name": "Product",
    "quantity_sold": "Qty",
    "price": "Unit Price",
    "stock_on_hand": "In Stock",
    "restock_level": "Reorder At",
}


def write_custom_csv(tmp_path):
    csv_path = tmp_path / "custom_sales.csv"
    csv_path.write_text(CUSTOM_CSV, encoding="utf-8")
    return csv_path


def select_mapping(window, mapping):
    for field, column in mapping.items():
        window.column_selectors[field].setCurrentText(column)


def test_sales_data_dropdowns_load_saved_file_on_startup(app):
    window = SalesReporterWindow()

    for field, selector in window.column_selectors.items():
        assert selector.count() == 7
        assert selector.currentText() == field
    assert not window.save_sales_button.isEnabled()
    window.close()


def test_sales_data_status_label_is_shown_on_page(app):
    window = SalesReporterWindow()
    assert window.sales_file_status.parent() is not None
    window.close()


def test_save_sales_data_persists_column_mapping(app, tmp_path):
    csv_path = write_custom_csv(tmp_path)
    window = SalesReporterWindow()
    window.sales_file_input.setText(str(csv_path))
    window.load_column_options(str(csv_path))

    assert all(selector.currentIndex() == -1 for selector in window.column_selectors.values())

    select_mapping(window, CUSTOM_MAPPING)
    window.save_sales_file()

    saved = config.load_config()
    assert saved["sales_file"] == str(csv_path)
    assert saved["column_mapping"] == CUSTOM_MAPPING
    assert window.sales_file_status.text() == "Sales data settings saved successfully."
    assert window.metric_labels["revenue"].text() == "KES 680.00"
    assert window.metric_labels["top_item"].text() == "Unga"
    window.close()


def test_saved_mapping_is_selected_when_app_reopens(app, tmp_path):
    csv_path = write_custom_csv(tmp_path)
    settings = config.load_config()
    settings["sales_file"] = str(csv_path)
    settings["column_mapping"] = CUSTOM_MAPPING
    config.save_config(settings)

    window = SalesReporterWindow()

    assert {field: selector.currentText() for field, selector in window.column_selectors.items()} == CUSTOM_MAPPING
    window.close()


def test_save_sales_data_rejects_duplicate_columns(app, tmp_path):
    csv_path = write_custom_csv(tmp_path)
    window = SalesReporterWindow()
    window.sales_file_input.setText(str(csv_path))
    window.load_column_options(str(csv_path))
    select_mapping(window, {**CUSTOM_MAPPING, "price": "Qty"})

    window.save_sales_file()

    assert "Used more than once: Qty" in window.sales_file_status.text()
    assert config.load_config()["sales_file"] == "data/sales.csv"
    window.close()


def test_save_sales_data_requires_every_field(app, tmp_path):
    csv_path = write_custom_csv(tmp_path)
    window = SalesReporterWindow()
    window.sales_file_input.setText(str(csv_path))
    window.load_column_options(str(csv_path))
    select_mapping(window, {field: column for field, column in CUSTOM_MAPPING.items() if field != "restock_level"})

    window.save_sales_file()

    assert window.sales_file_status.text() == "Select a column for: Restock Level."
    assert config.load_config()["column_mapping"]["restock_level"] == "restock_level"
    window.close()


def test_save_sales_data_reads_columns_for_typed_path(app, tmp_path):
    csv_path = write_custom_csv(tmp_path)
    window = SalesReporterWindow()
    window.sales_file_input.setText(str(csv_path))

    window.save_sales_file()

    assert window.column_selectors["item_name"].findText("Product") != -1
    assert window.sales_file_status.text().startswith("Select a column for: Transaction ID")
    window.close()


from datetime import date, timedelta

from app.gui import NO_DATE_COLUMN


def write_dated_csv(tmp_path):
    today = date.today()
    rows = [
        ("R1", "Unga", 3, 180, 12, 10, (today - timedelta(days=40)).isoformat()),
        ("R2", "Milk", 2, 70, 8, 10, (today - timedelta(days=1)).isoformat()),
        ("R3", "Bread", 4, 65, 15, 8, today.strftime("%d/%m/%Y")),
    ]
    csv_path = tmp_path / "dated_sales.csv"
    csv_path.write_text(
        "transaction_id,item_name,quantity_sold,price,stock_on_hand,restock_level,Sale Date\n"
        + "".join(",".join(str(value) for value in row) + "\n" for row in rows),
        encoding="utf-8",
    )
    return csv_path


def use_dated_csv(tmp_path, period="All data"):
    csv_path = write_dated_csv(tmp_path)
    settings = config.load_config()
    settings.update(sales_file=str(csv_path), date_column="Sale Date", report_period=period)
    config.save_config(settings)
    return csv_path


def test_date_selector_offers_no_date_column_first(app):
    window = SalesReporterWindow()

    assert window.date_selector.itemText(0) == NO_DATE_COLUMN
    assert window.date_selector.currentText() == NO_DATE_COLUMN
    assert window.date_selector.findText("date") != -1
    window.close()


def test_new_file_preselects_a_date_column_and_saves_it(app, tmp_path):
    csv_path = write_dated_csv(tmp_path)
    window = SalesReporterWindow()
    window.sales_file_input.setText(str(csv_path))

    window.save_sales_file()

    assert window.date_selector.currentText() == "Sale Date"
    assert config.load_config()["date_column"] == "Sale Date"
    assert window.period_selector.isEnabled()
    window.close()


def test_date_column_cannot_reuse_a_mapped_column(app, tmp_path):
    csv_path = write_dated_csv(tmp_path)
    window = SalesReporterWindow()
    window.sales_file_input.setText(str(csv_path))
    window.load_column_options(str(csv_path))
    window.date_selector.setCurrentText("item_name")

    window.save_sales_file()

    assert "Used more than once: item_name" in window.sales_file_status.text()
    window.close()


def test_period_selector_disabled_without_date_column(app):
    window = SalesReporterWindow()

    assert not window.period_selector.isEnabled()
    assert "Choose a date column on the Sales Data page" in window.period_label.text()
    window.close()


def test_dashboard_filters_by_period(app, tmp_path):
    use_dated_csv(tmp_path)
    window = SalesReporterWindow()
    assert window.metric_labels["transactions"].text() == "3"

    window.period_selector.setCurrentText("Today")

    assert window.metric_labels["transactions"].text() == "1"
    assert window.metric_labels["top_item"].text() == "Bread"
    assert window.period_label.text() == f"Showing {date.today().strftime('%d %B %Y')}."
    assert config.load_config()["report_period"] == "Today"
    window.close()


def test_dashboard_reopens_with_saved_period(app, tmp_path):
    use_dated_csv(tmp_path, period="Yesterday")
    window = SalesReporterWindow()

    assert window.period_selector.currentText() == "Yesterday"
    assert window.metric_labels["top_item"].text() == "Milk"
    window.close()


def test_dashboard_custom_range(app, tmp_path):
    use_dated_csv(tmp_path)
    window = SalesReporterWindow()
    window.period_selector.setCurrentText("Custom range")
    assert window.start_date.isVisibleTo(window) and window.end_date.isVisibleTo(window)

    window.start_date.setDate(QDate.currentDate().addDays(-45))
    window.end_date.setDate(QDate.currentDate().addDays(-30))

    assert window.metric_labels["top_item"].text() == "Unga"
    assert config.load_config()["report_period"] == "All data"
    window.close()


def test_dashboard_rejects_reversed_custom_range(app, tmp_path):
    use_dated_csv(tmp_path)
    window = SalesReporterWindow()
    window.period_selector.setCurrentText("Custom range")

    window.start_date.setDate(QDate.currentDate().addDays(1))

    assert "start date is after the end date" in window.dashboard_error.text()
    window.close()


def test_dashboard_shows_no_sales_for_empty_period(app, tmp_path):
    csv_path = use_dated_csv(tmp_path)
    window = SalesReporterWindow()
    window.period_selector.setCurrentText("Custom range")
    window.start_date.setDate(QDate.currentDate().addDays(-400))
    window.end_date.setDate(QDate.currentDate().addDays(-300))

    assert window.metric_labels["revenue"].text() == "KES 0.00"
    assert window.metric_labels["top_item"].text() == "No sales"
    window.close()


def test_send_report_uses_dashboard_period(app, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr("app.gui.send_report_now", lambda config, **kwargs: calls.append(kwargs) or ["owner@example.com"])
    use_dated_csv(tmp_path)
    window = SalesReporterWindow()
    window.period_selector.setCurrentText("This week")

    window.send_report()
    assert window.send_task.wait(5000)
    QApplication.processEvents()

    assert calls == [{"period": "This week", "custom_range": None}]
    window.close()


def test_sales_data_accepts_xlsx_file(app, tmp_path):
    xlsx_path = tmp_path / "custom_sales.xlsx"
    pd.read_csv(io.StringIO(CUSTOM_CSV)).to_excel(xlsx_path, index=False, engine="openpyxl")
    window = SalesReporterWindow()
    window.sales_file_input.setText(str(xlsx_path))
    window.load_column_options(str(xlsx_path))
    select_mapping(window, CUSTOM_MAPPING)

    window.save_sales_file()

    assert window.sales_file_status.text() == "Sales data settings saved successfully."
    assert config.load_config()["sales_file"] == str(xlsx_path)
    assert window.metric_labels["revenue"].text() == "KES 680.00"
    window.close()


def test_sales_data_rejects_unsupported_file_type(app, tmp_path):
    other = tmp_path / "sales.xls"
    other.write_bytes(b"old excel")
    window = SalesReporterWindow()
    window.sales_file_input.setText(str(other))

    window.save_sales_file()

    assert window.sales_file_status.text() == "Please select a .csv or .xlsx sales file."
    window.close()


def test_business_settings_shows_data_folder(app):
    window = SalesReporterWindow()

    assert str(config.CONFIG_PATH.parent) in window.data_folder_label.text()
    window.close()
