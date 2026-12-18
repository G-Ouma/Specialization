import io

import pandas as pd
import pytest
from PySide6.QtCore import QDate
from PySide6.QtWidgets import QApplication
from app import config
from app.gui import SalesReporterWindow


def low_stock_frame(items):
    return pd.DataFrame({"stock_on_hand": [5] * len(items), "restock_level": [10] * len(items)}, index=items)


def mock_dashboard_data(monkeypatch, reports):
    monkeypatch.setattr("app.pages.dashboard.load_config", lambda: {"business_name": "Test Business", "sales_file": "sales.csv", "column_mapping": {}, "currency": "KES"})
    monkeypatch.setattr("app.pages.dashboard.resolve_sales_file_path", lambda path: path)
    monkeypatch.setattr("app.pages.dashboard.generate_sales_report", lambda *args, **kwargs: reports.pop(0))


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
        "Dashboard", "Business Settings", "Sales Data", "Email Settings", "Report History", "To-do List", "Licence", "Help"
    ]
    window.close()


def test_navigation_switches_pages(app):
    window = SalesReporterWindow()
    window.navigation.setCurrentRow(2)
    assert window.pages.currentIndex() == 2
    window.close()


def test_dashboard_displays_sales_metrics(app, monkeypatch):
    report = {"metrics": {"total_revenue": 5045, "total_transactions": 12, "top_selling_item": "Unga"}, "low_stock": low_stock_frame(["Milk", "Sugar", "Cooking Oil"])}
    mock_dashboard_data(monkeypatch, [report])
    window = SalesReporterWindow()

    assert window.dashboard_page.metric_labels["revenue"].text() == "KES 5,045.00"
    assert window.dashboard_page.metric_labels["transactions"].text() == "12"
    assert window.dashboard_page.metric_labels["top_item"].text() == "Unga"
    assert window.dashboard_page.metric_labels["low_stock"].text() == "3"
    assert not window.dashboard_page.dashboard_error.text()
    window.close()


def test_dashboard_refresh_updates_metrics(app, monkeypatch):
    first_report = {"metrics": {"total_revenue": 1000, "total_transactions": 5, "top_selling_item": "Rice"}, "low_stock": low_stock_frame([])}
    second_report = {"metrics": {"total_revenue": 2500, "total_transactions": 10, "top_selling_item": "Unga"}, "low_stock": low_stock_frame(["Milk"])}
    mock_dashboard_data(monkeypatch, [first_report, second_report])
    window = SalesReporterWindow()

    window.dashboard_page.refresh()

    assert window.dashboard_page.metric_labels["revenue"].text() == "KES 2,500.00"
    assert window.dashboard_page.metric_labels["transactions"].text() == "10"
    assert window.dashboard_page.metric_labels["top_item"].text() == "Unga"
    assert window.dashboard_page.metric_labels["low_stock"].text() == "1"
    window.close()


def test_dashboard_handles_reporting_error(app, monkeypatch):
    monkeypatch.setattr("app.pages.dashboard.load_config", lambda: {"business_name": "Test Business", "sales_file": "sales.csv", "column_mapping": {}, "currency": "KES"})
    monkeypatch.setattr("app.pages.dashboard.resolve_sales_file_path", lambda path: path)
    monkeypatch.setattr("app.pages.dashboard.generate_sales_report", lambda *args, **kwargs: (_ for _ in ()).throw(FileNotFoundError("Sales file missing")))
    window = SalesReporterWindow()

    assert all(label.text() == "—" for label in window.dashboard_page.metric_labels.values())
    message = window.dashboard_page.dashboard_error.text()
    assert message.startswith("Couldn't load your sales data. Can't find")
    assert "Sales Data page" in message
    assert "Errno" not in message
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
        window.sales_data_page.column_selectors[field].setCurrentText(column)


def test_sales_data_dropdowns_load_saved_file_on_startup(app):
    window = SalesReporterWindow()

    for field, selector in window.sales_data_page.column_selectors.items():
        assert selector.count() == 7
        assert selector.currentText() == field
    assert not window.sales_data_page.save_sales_button.isEnabled()
    window.close()


def test_sales_data_status_label_is_shown_on_page(app):
    window = SalesReporterWindow()
    assert window.sales_data_page.sales_file_status.parent() is not None
    window.close()


def test_save_sales_data_persists_column_mapping(app, tmp_path):
    csv_path = write_custom_csv(tmp_path)
    window = SalesReporterWindow()
    window.sales_data_page.sales_file_input.setText(str(csv_path))
    window.sales_data_page.load_column_options(str(csv_path))

    assert all(selector.currentIndex() == -1 for selector in window.sales_data_page.column_selectors.values())

    select_mapping(window, CUSTOM_MAPPING)
    window.sales_data_page.save_sales_file()

    saved = config.load_config()
    assert saved["sales_file"] == str(csv_path)
    assert saved["column_mapping"] == CUSTOM_MAPPING
    assert window.sales_data_page.sales_file_status.text().startswith("Sales data settings saved successfully. No sale date column is chosen")
    assert window.dashboard_page.metric_labels["revenue"].text() == "KES 680.00"
    assert window.dashboard_page.metric_labels["top_item"].text() == "Unga"
    window.close()


def test_saved_mapping_is_selected_when_app_reopens(app, tmp_path):
    csv_path = write_custom_csv(tmp_path)
    settings = config.load_config()
    settings["sales_file"] = str(csv_path)
    settings["column_mapping"] = CUSTOM_MAPPING
    config.save_config(settings)

    window = SalesReporterWindow()

    assert {field: selector.currentText() for field, selector in window.sales_data_page.column_selectors.items()} == CUSTOM_MAPPING
    window.close()


def test_save_sales_data_rejects_duplicate_columns(app, tmp_path):
    csv_path = write_custom_csv(tmp_path)
    window = SalesReporterWindow()
    window.sales_data_page.sales_file_input.setText(str(csv_path))
    window.sales_data_page.load_column_options(str(csv_path))
    select_mapping(window, {**CUSTOM_MAPPING, "price": "Qty"})

    window.sales_data_page.save_sales_file()

    assert "Used more than once: Qty" in window.sales_data_page.sales_file_status.text()
    assert config.load_config()["sales_file"] == "data/sales.csv"
    window.close()


def test_save_sales_data_requires_every_field(app, tmp_path):
    csv_path = write_custom_csv(tmp_path)
    window = SalesReporterWindow()
    window.sales_data_page.sales_file_input.setText(str(csv_path))
    window.sales_data_page.load_column_options(str(csv_path))
    select_mapping(window, {field: column for field, column in CUSTOM_MAPPING.items() if field != "restock_level"})

    window.sales_data_page.save_sales_file()

    assert window.sales_data_page.sales_file_status.text() == "Select a column for: Restock Level."
    assert config.load_config()["column_mapping"]["restock_level"] == "restock_level"
    window.close()


def test_save_sales_data_reads_columns_for_typed_path(app, tmp_path):
    csv_path = write_custom_csv(tmp_path)
    window = SalesReporterWindow()
    window.sales_data_page.sales_file_input.setText(str(csv_path))

    window.sales_data_page.save_sales_file()

    assert window.sales_data_page.column_selectors["item_name"].findText("Product") != -1
    assert window.sales_data_page.sales_file_status.text().startswith("Select a column for: Transaction ID")
    window.close()


from datetime import date, timedelta

from app.pages.sales_data import NO_DATE_COLUMN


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

    assert window.sales_data_page.date_selector.itemText(0) == NO_DATE_COLUMN
    assert window.sales_data_page.date_selector.currentText() == NO_DATE_COLUMN
    assert window.sales_data_page.date_selector.findText("date") != -1
    window.close()


def test_new_file_preselects_a_date_column_and_saves_it(app, tmp_path):
    csv_path = write_dated_csv(tmp_path)
    window = SalesReporterWindow()
    window.sales_data_page.sales_file_input.setText(str(csv_path))

    window.sales_data_page.save_sales_file()

    assert window.sales_data_page.date_selector.currentText() == "Sale Date"
    assert config.load_config()["date_column"] == "Sale Date"
    assert window.dashboard_page.period_selector.isEnabled()
    window.close()


def test_date_column_cannot_reuse_a_mapped_column(app, tmp_path):
    csv_path = write_dated_csv(tmp_path)
    window = SalesReporterWindow()
    window.sales_data_page.sales_file_input.setText(str(csv_path))
    window.sales_data_page.load_column_options(str(csv_path))
    window.sales_data_page.date_selector.setCurrentText("item_name")

    window.sales_data_page.save_sales_file()

    assert "Used more than once: item_name" in window.sales_data_page.sales_file_status.text()
    window.close()


def test_period_selector_disabled_without_date_column(app):
    window = SalesReporterWindow()

    assert not window.dashboard_page.period_selector.isEnabled()
    assert "Choose a date column on the Sales Data page" in window.dashboard_page.period_label.text()
    window.close()


def test_dashboard_filters_by_period(app, tmp_path):
    use_dated_csv(tmp_path)
    window = SalesReporterWindow()
    assert window.dashboard_page.metric_labels["transactions"].text() == "3"

    window.dashboard_page.period_selector.setCurrentText("Today")

    assert window.dashboard_page.metric_labels["transactions"].text() == "1"
    assert window.dashboard_page.metric_labels["top_item"].text() == "Bread"
    assert window.dashboard_page.period_label.text() == f"Showing {date.today().strftime('%d %B %Y')}."
    assert config.load_config()["report_period"] == "Today"
    window.close()


def test_dashboard_reopens_with_saved_period(app, tmp_path):
    use_dated_csv(tmp_path, period="Yesterday")
    window = SalesReporterWindow()

    assert window.dashboard_page.period_selector.currentText() == "Yesterday"
    assert window.dashboard_page.metric_labels["top_item"].text() == "Milk"
    window.close()


def test_dashboard_custom_range(app, tmp_path):
    use_dated_csv(tmp_path)
    window = SalesReporterWindow()
    window.dashboard_page.period_selector.setCurrentText("Custom range")
    assert window.dashboard_page.start_date.isVisibleTo(window) and window.dashboard_page.end_date.isVisibleTo(window)

    window.dashboard_page.start_date.setDate(QDate.currentDate().addDays(-45))
    window.dashboard_page.end_date.setDate(QDate.currentDate().addDays(-30))

    assert window.dashboard_page.metric_labels["top_item"].text() == "Unga"
    assert config.load_config()["report_period"] == "All data"
    window.close()


def test_dashboard_rejects_reversed_custom_range(app, tmp_path):
    use_dated_csv(tmp_path)
    window = SalesReporterWindow()
    window.dashboard_page.period_selector.setCurrentText("Custom range")

    window.dashboard_page.start_date.setDate(QDate.currentDate().addDays(1))

    assert "start date is after the end date" in window.dashboard_page.dashboard_error.text()
    window.close()


def test_dashboard_shows_no_sales_for_empty_period(app, tmp_path):
    csv_path = use_dated_csv(tmp_path)
    window = SalesReporterWindow()
    window.dashboard_page.period_selector.setCurrentText("Custom range")
    window.dashboard_page.start_date.setDate(QDate.currentDate().addDays(-400))
    window.dashboard_page.end_date.setDate(QDate.currentDate().addDays(-300))

    assert window.dashboard_page.metric_labels["revenue"].text() == "KES 0.00"
    assert window.dashboard_page.metric_labels["top_item"].text() == "No sales"
    window.close()


def test_send_report_uses_dashboard_period(app, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr("app.pages.dashboard.send_report_now", lambda config, **kwargs: calls.append(kwargs) or ["owner@example.com"])
    use_dated_csv(tmp_path)
    window = SalesReporterWindow()
    window.dashboard_page.period_selector.setCurrentText("This week")

    window.dashboard_page.send_report()
    assert window.dashboard_page.send_task.wait(5000)
    QApplication.processEvents()

    assert calls == [{"period": "This week", "custom_range": None}]
    window.close()


def test_sales_data_accepts_xlsx_file(app, tmp_path):
    xlsx_path = tmp_path / "custom_sales.xlsx"
    pd.read_csv(io.StringIO(CUSTOM_CSV)).to_excel(xlsx_path, index=False, engine="openpyxl")
    window = SalesReporterWindow()
    window.sales_data_page.sales_file_input.setText(str(xlsx_path))
    window.sales_data_page.load_column_options(str(xlsx_path))
    select_mapping(window, CUSTOM_MAPPING)

    window.sales_data_page.save_sales_file()

    assert window.sales_data_page.sales_file_status.text().startswith("Sales data settings saved successfully. No sale date column is chosen")
    assert config.load_config()["sales_file"] == str(xlsx_path)
    assert window.dashboard_page.metric_labels["revenue"].text() == "KES 680.00"
    window.close()


def test_sales_data_rejects_unsupported_file_type(app, tmp_path):
    other = tmp_path / "sales.xls"
    other.write_bytes(b"old excel")
    window = SalesReporterWindow()
    window.sales_data_page.sales_file_input.setText(str(other))

    window.sales_data_page.save_sales_file()

    assert window.sales_data_page.sales_file_status.text() == "Please select a .csv or .xlsx sales file."
    window.close()


def test_business_settings_shows_data_folder(app):
    window = SalesReporterWindow()

    assert str(config.CONFIG_PATH.parent) in window.business_settings_page.data_folder_label.text()
    window.close()


def test_dashboard_charts_show_sales_for_the_period(app, tmp_path):
    use_dated_csv(tmp_path, period="This month" if date.today().day > 1 else "All data")
    window = SalesReporterWindow()
    dashboard = window.dashboard_page

    dashboard.period_selector.setCurrentText("All data")

    assert dashboard.top_items_chart.items() == ["Unga", "Bread", "Milk"]
    assert dashboard.trend_chart.title_label.text() == "Revenue by Month"
    assert not dashboard.trend_chart.view.isHidden()

    dashboard.period_selector.setCurrentText("Today")

    assert dashboard.top_items_chart.items() == ["Bread"]
    assert dashboard.trend_chart.title_label.text() == "Revenue by Day"
    assert dashboard.trend_chart.labels == [date.today().strftime("%d %b")]
    window.close()


def test_dashboard_trend_chart_asks_for_a_date_column(app):
    window = SalesReporterWindow()

    assert window.dashboard_page.trend_chart.view.isHidden()
    assert "Choose a date column" in window.dashboard_page.trend_chart.empty_label.text()
    assert window.dashboard_page.top_items_chart.items()[0] == "Unga"
    window.close()


def test_appearance_dropdown_is_readable_on_the_sidebar(app):
    window = SalesReporterWindow()

    for theme in ("Light", "Dark"):
        window.theme_selector.setCurrentText(theme)
        # The dropdown sits on the dark sidebar in both themes, so it needs light text on its own background.
        assert "QComboBox#themeSelector" in QApplication.instance().styleSheet()
        window.theme_selector.ensurePolished()
        assert window.theme_selector.palette().color(window.theme_selector.foregroundRole()).name() == "#ffffff"
    assert window.theme_selector.parentWidget().objectName() == "sidebar"
    window.close()


def test_dashboard_lists_low_stock_products_most_urgent_first(app):
    # Sample data: Milk 8/10, Sugar 6/10, Cooking Oil 4/8, so Cooking Oil has the smallest share left.
    window = SalesReporterWindow()
    table = window.dashboard_page.low_stock_table

    assert table.items() == ["Cooking Oil", "Sugar", "Milk"]
    assert [table.table.item(0, column).text() for column in range(4)] == ["Cooking Oil", "4", "8", "Low"]
    assert table.empty_label.isHidden()
    window.close()


def test_dashboard_low_stock_table_empty_and_error_messages(app, monkeypatch):
    mock_dashboard_data(monkeypatch, [{"metrics": {"total_revenue": 1, "total_transactions": 1, "top_selling_item": "Rice"}, "low_stock": low_stock_frame([])}])
    window = SalesReporterWindow()
    table = window.dashboard_page.low_stock_table

    assert table.table.isHidden()
    assert table.empty_label.text() == "All products are above their restock level."

    monkeypatch.setattr("app.pages.dashboard.generate_sales_report", lambda *args, **kwargs: (_ for _ in ()).throw(FileNotFoundError("gone")))
    window.dashboard_page.refresh()
    assert "can't be read" in table.empty_label.text()
    window.close()


def test_out_of_stock_status_stays_readable_in_dark_theme(app):
    from app.theme import palette

    window = SalesReporterWindow()
    table = window.dashboard_page.low_stock_table
    table.show_items(pd.DataFrame({"stock_on_hand": [0], "restock_level": [5]}, index=["Bread"]))

    window.theme_selector.setCurrentText("Dark")
    assert table.table.item(0, 3).text() == "Out of stock"
    assert table.table.item(0, 3).foreground().color().name() == palette("Dark")["danger"].lower()

    window.theme_selector.setCurrentText("Light")
    assert table.table.item(0, 3).foreground().color().name() == palette("Light")["danger"].lower()
    window.close()


def test_open_data_folder_opens_the_settings_folder(app, monkeypatch):
    from app.pages import business_settings

    opened = []
    monkeypatch.setattr(business_settings.QDesktopServices, "openUrl", lambda url: opened.append(url.toLocalFile()))
    page = business_settings.BusinessSettingsPage()

    page.open_data_folder()

    assert opened == [str(config.CONFIG_PATH.parent)]
    assert "logs" in page.data_folder_label.text()


def test_each_page_has_an_icon(app):
    window = SalesReporterWindow(tray_available=False)
    assert all(not window.navigation.item(i).icon().isNull() for i in range(window.navigation.count()))
    assert not window.sidebar_toggle.icon().isNull()


def test_hamburger_collapses_the_sidebar_to_icons_and_remembers_it(app):
    from app.gui import PAGE_NAMES, SIDEBAR_COLLAPSED_WIDTH, SIDEBAR_WIDTH

    window = SalesReporterWindow(tray_available=False)
    assert window.sidebar.width() == SIDEBAR_WIDTH or window.sidebar.maximumWidth() == SIDEBAR_WIDTH

    window.sidebar_toggle.click()

    assert window.sidebar.maximumWidth() == SIDEBAR_COLLAPSED_WIDTH
    assert [window.navigation.item(i).text() for i in range(len(PAGE_NAMES))] == [""] * len(PAGE_NAMES)
    assert window.navigation.item(3).toolTip() == "Email Settings"
    assert window.theme_selector.isHidden() and window.sidebar_title.isHidden()
    assert config.load_config()["sidebar_collapsed"] is True

    reopened = SalesReporterWindow(tray_available=False)
    assert reopened.sidebar_collapsed

    reopened.sidebar_toggle.click()
    assert reopened.sidebar.maximumWidth() == SIDEBAR_WIDTH
    assert reopened.navigation.item(0).text() == "Dashboard"
    assert config.load_config()["sidebar_collapsed"] is False


def test_selected_page_has_no_focus_box(app):
    from app.theme import build_stylesheet

    assert "outline: none" in build_stylesheet("Light").split("QListWidget {", 1)[1].split("}", 1)[0]


def test_collapsed_sidebar_has_no_sideways_scrollbar(app):
    from PySide6.QtCore import Qt

    window = SalesReporterWindow(tray_available=False)
    assert window.navigation.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff


def white_columns_centre(image, rect):
    """Middle x of the white (icon) pixels inside rect of a sidebar screenshot."""
    xs = [x for x in range(rect.left(), rect.right() + 1) for y in range(rect.top(), rect.bottom() + 1)
          if min(image.pixelColor(x, y).getRgb()[:3]) > 190]
    assert xs, "no icon pixels found"
    return (min(xs) + max(xs)) / 2


@pytest.mark.parametrize("collapsed", [True, False])
def test_page_icons_line_up_under_the_hamburger(app, collapsed):
    from app.theme import build_stylesheet

    app.setStyleSheet(build_stylesheet("Dark"))
    window = SalesReporterWindow(tray_available=False)
    window.set_sidebar_collapsed(collapsed)
    window.resize(1100, 700)
    window.show()
    app.processEvents()
    image = window.sidebar.grab().toImage()

    toggle = window.sidebar_toggle.geometry()
    toggle_centre = white_columns_centre(image, toggle.adjusted(4, 4, -4, -4))
    for row in range(window.navigation.count()):
        item_rect = window.navigation.visualItemRect(window.navigation.item(row))
        top_left = window.navigation.viewport().mapTo(window.sidebar, item_rect.topLeft())
        icon_strip = item_rect.translated(top_left - item_rect.topLeft())
        icon_strip.setWidth(min(icon_strip.width(), 40))  # the icon, not the page name
        assert abs(white_columns_centre(image, icon_strip.adjusted(0, 4, 0, -4)) - toggle_centre) <= 1, row
    window.close()


def test_saving_without_a_date_column_suggests_a_likely_one(app, tmp_path):
    csv_path = tmp_path / "dated_sales.csv"
    csv_path.write_text(CUSTOM_CSV.replace("Reorder At\n", "Reorder At,Sale Date\n", 1).replace("10\n", "10,2026-12-17\n"), encoding="utf-8")
    window = SalesReporterWindow(tray_available=False)
    window.sales_data_page.sales_file_input.setText(str(csv_path))
    window.sales_data_page.load_column_options(str(csv_path))
    select_mapping(window, CUSTOM_MAPPING)
    window.sales_data_page.date_selector.setCurrentIndex(0)  # "no date column"

    window.sales_data_page.save_sales_file()

    status = window.sales_data_page.sales_file_status.text()
    assert "cover every sale" in status
    assert "\"Sale Date\" looks like it holds dates" in status
    window.close()
