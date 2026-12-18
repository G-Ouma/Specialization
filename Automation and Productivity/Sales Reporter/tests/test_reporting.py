import pandas as pd
import pytest
from app.reporting import REQUIRED_COLUMNS

from datetime import date

from app.reporting import (
    period_range,
    describe_period,
    load_sales_data,
    calculate_sales_metrics,
    check_inventory,
    generate_sales_report,
    revenue_by_item,
    revenue_over_time,
    restock_list,
)


@pytest.fixture
def sample_data():
    return pd.DataFrame([
        ["T001", "Unga", 3, 180, 12, 10],
        ["T002", "Milk", 2, 70, 8, 10],
        ["T003", "Bread", 4, 65, 15, 8],
        ["T004", "Unga", 5, 180, 12, 10],
        ["T005", "Sugar", 2, 160, 6, 10],
        ["T006", "Milk", 3, 70, 8, 10],
        ["T007", "Rice", 2, 220, 20, 10],
        ["T008", "Bread", 3, 65, 15, 8],
        ["T009", "Cooking Oil", 2, 350, 4, 8],
        ["T010", "Unga", 4, 180, 12, 10],
        ["T011", "Sugar", 3, 160, 6, 10],
        ["T012", "Milk", 2, 70, 8, 10]
    ], columns=[
        "transaction_id", "item_name", "quantity_sold",
        "price", "stock_on_hand", "restock_level"
    ])


def test_load_sales_data(sample_data, tmp_path):
    file_path = tmp_path / "sales.csv"
    sample_data.to_csv(file_path, index=False)

    result = load_sales_data(file_path)

    assert len(result) == 12
    assert "quantity_sold" in result.columns


def test_load_sales_data_missing_columns(tmp_path):
    file_path = tmp_path / "invalid.csv"
    pd.DataFrame({"item_name": ["Unga"]}).to_csv(file_path, index=False)

    with pytest.raises(ValueError, match="Missing columns in the sales file"):
        load_sales_data(file_path)


def test_calculate_sales_metrics(sample_data):
    metrics = calculate_sales_metrics(sample_data)

    assert metrics["total_revenue"] == 5045
    assert metrics["total_transactions"] == 12
    assert metrics["top_selling_item"] == "Unga"
    assert metrics["top_selling_quantity"] == 12


def test_check_inventory(sample_data):
    low_stock = check_inventory(sample_data)

    assert set(low_stock.index) == {"Milk", "Sugar", "Cooking Oil"}
    assert len(low_stock) == 3


def test_generate_sales_report(sample_data, tmp_path):
    file_path = tmp_path / "sales.csv"
    sample_data.to_csv(file_path, index=False)

    report = generate_sales_report(file_path)

    assert report["metrics"]["total_revenue"] == 5045
    assert report["metrics"]["total_transactions"] == 12
    assert len(report["low_stock"]) == 3


def test_invalid_numeric_data(sample_data, tmp_path):
    sample_data["price"] = sample_data["price"].astype(str)
    sample_data.loc[0, "price"] = "invalid"

    file_path = tmp_path / "invalid.csv"
    sample_data.to_csv(file_path, index=False)

    with pytest.raises(ValueError):
        load_sales_data(file_path)


def test_load_sales_data_with_custom_column_mapping(tmp_path):
    data = pd.DataFrame({
        "Receipt No.": ["T001"],
        "Description": ["Unga"],
        "Units Sold": [3],
        "Selling Price": [180],
        "Available": [12],
        "Reorder Point": [10]
    })

    file_path = tmp_path / "custom_sales.csv"
    data.to_csv(file_path, index=False)

    mapping = {
        "transaction_id": "Receipt No.",
        "item_name": "Description",
        "quantity_sold": "Units Sold",
        "price": "Selling Price",
        "stock_on_hand": "Available",
        "restock_level": "Reorder Point"
    }

    result = load_sales_data(file_path, mapping)

    assert list(result.columns) == REQUIRED_COLUMNS
    assert result.loc[0, "item_name"] == "Unga"
    assert result.loc[0, "quantity_sold"] == 3


DATED_CSV = (
    "id,item,qty,price,stock,reorder,Sale Date\n"
    "T1,Unga,3,180,12,10,01/12/2026\n"
    "T2,Milk,2,70,8,10,2026-12-14\n"
    "T3,Unga,5,180,9,10,16/12/2026\n"
    "T4,Bread,4,65,15,8,17/12/2026\n"
    "T5,Milk,1,70,12,10,17/12/2026\n"
)
DATED_MAPPING = {
    "transaction_id": "id", "item_name": "item", "quantity_sold": "qty",
    "price": "price", "stock_on_hand": "stock", "restock_level": "reorder",
}


@pytest.fixture
def dated_csv(tmp_path):
    path = tmp_path / "dated.csv"
    path.write_text(DATED_CSV, encoding="utf-8")
    return path


@pytest.mark.parametrize("period,expected", [
    ("Today", (date(2026, 12, 17), date(2026, 12, 17))),
    ("Yesterday", (date(2026, 12, 16), date(2026, 12, 16))),
    ("This week", (date(2026, 12, 14), date(2026, 12, 17))),
    ("This month", (date(2026, 12, 1), date(2026, 12, 17))),
    ("All data", None),
])
def test_period_range(period, expected):
    assert period_range(period, today=date(2026, 12, 17)) == expected


def test_period_range_rejects_unknown_period():
    with pytest.raises(ValueError, match="Unknown report period"):
        period_range("Last decade")


def test_describe_period():
    assert describe_period(None) == "All sales in the file"
    assert describe_period((date(2026, 12, 17), date(2026, 12, 17))) == "17 December 2026"
    assert describe_period((date(2026, 12, 14), date(2026, 12, 17))) == "14 December 2026 to 17 December 2026"


def test_load_sales_data_parses_day_first_and_iso_dates(dated_csv):
    df = load_sales_data(dated_csv, DATED_MAPPING, "Sale Date")

    assert list(df["date"].dt.date) == [date(2026, 12, 1), date(2026, 12, 14), date(2026, 12, 16), date(2026, 12, 17), date(2026, 12, 17)]


def test_load_sales_data_reports_unreadable_dates(tmp_path):
    path = tmp_path / "bad_dates.csv"
    path.write_text(DATED_CSV.replace("2026-12-14", "next tuesday"), encoding="utf-8")

    with pytest.raises(ValueError, match="column 'Sale Date' on row 3"):
        load_sales_data(path, DATED_MAPPING, "Sale Date")


def test_load_sales_data_requires_date_column_to_exist(dated_csv):
    with pytest.raises(ValueError, match="Missing columns in the sales file: Date"):
        load_sales_data(dated_csv, DATED_MAPPING, "Date")


def test_generate_sales_report_for_one_day(dated_csv):
    report = generate_sales_report(dated_csv, DATED_MAPPING, "Sale Date", (date(2026, 12, 17), date(2026, 12, 17)))

    assert report["metrics"]["total_revenue"] == 4 * 65 + 70
    assert report["metrics"]["total_transactions"] == 2
    assert report["metrics"]["top_selling_item"] == "Bread"
    assert report["period"] == "17 December 2026"
    assert set(report["low_stock"].index) == {"Unga"}


def test_generate_sales_report_stock_uses_records_up_to_end_date(dated_csv):
    report = generate_sales_report(dated_csv, DATED_MAPPING, "Sale Date", (date(2026, 12, 14), date(2026, 12, 14)))

    assert report["metrics"]["total_revenue"] == 140
    assert set(report["low_stock"].index) == {"Milk"}


def test_generate_sales_report_with_no_sales_in_period(dated_csv):
    report = generate_sales_report(dated_csv, DATED_MAPPING, "Sale Date", (date(2026, 11, 1), date(2026, 11, 30)))

    assert report["metrics"] == {"total_revenue": 0, "total_transactions": 0, "top_selling_item": "No sales", "top_selling_quantity": 0}
    assert report["low_stock"].empty


def test_generate_sales_report_all_data_with_date_column(dated_csv):
    report = generate_sales_report(dated_csv, DATED_MAPPING, "Sale Date")

    assert report["metrics"]["total_transactions"] == 5
    assert report["period"] == "All sales in the file"
    assert set(report["low_stock"].index) == {"Unga"}


def test_generate_sales_report_needs_date_column_to_filter(dated_csv):
    with pytest.raises(ValueError, match="Choose a date column"):
        generate_sales_report(dated_csv, DATED_MAPPING, None, (date(2026, 12, 1), date(2026, 12, 1)))


def test_load_sales_data_reads_iso_dates_year_month_day(tmp_path):
    path = tmp_path / "iso.csv"
    path.write_text(DATED_CSV.replace("2026-12-14", "2026-11-07").replace("01/12/2026", "07/11/2026"), encoding="utf-8")

    df = load_sales_data(path, DATED_MAPPING, "Sale Date")

    assert df["date"].dt.date.iloc[0] == date(2026, 11, 7)
    assert df["date"].dt.date.iloc[1] == date(2026, 11, 7)


from datetime import datetime

from app.reporting import read_sales_file, read_column_names, is_supported_sales_file


def write_xlsx(path, frame, sheet_name="Sales"):
    frame.to_excel(path, sheet_name=sheet_name, index=False, engine="openpyxl")
    return path


def test_xlsx_report_matches_csv_report(sample_data, tmp_path):
    csv_path = tmp_path / "sales.csv"
    sample_data.to_csv(csv_path, index=False)
    xlsx_path = write_xlsx(tmp_path / "sales.xlsx", sample_data)

    csv_report = generate_sales_report(csv_path)
    xlsx_report = generate_sales_report(xlsx_path)

    assert xlsx_report["metrics"] == csv_report["metrics"]
    assert list(xlsx_report["low_stock"].index) == list(csv_report["low_stock"].index)


def test_xlsx_uses_first_sheet(sample_data, tmp_path):
    path = tmp_path / "book.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        sample_data.to_excel(writer, sheet_name="Sales", index=False)
        pd.DataFrame({"note": ["ignore me"]}).to_excel(writer, sheet_name="Notes", index=False)

    assert read_column_names(path) == REQUIRED_COLUMNS


def test_xlsx_with_real_excel_dates_and_custom_headings(tmp_path):
    frame = pd.DataFrame({
        "Receipt": ["R1", "R2", "R3"],
        "Product": ["Unga", "Milk", "Unga"],
        "Qty": [3, 2, 5],
        "Price": [180, 70, 180],
        "Stock": [12, 8, 9],
        "Reorder": [10, 10, 10],
        "Sale Date": [datetime(2026, 11, 7), datetime(2026, 12, 16), datetime(2026, 12, 17)],
    })
    path = write_xlsx(tmp_path / "dated.xlsx", frame)
    mapping = {"transaction_id": "Receipt", "item_name": "Product", "quantity_sold": "Qty",
               "price": "Price", "stock_on_hand": "Stock", "restock_level": "Reorder"}

    report = generate_sales_report(path, mapping, "Sale Date", (date(2026, 11, 7), date(2026, 11, 7)))

    assert report["metrics"]["total_revenue"] == 540
    assert report["metrics"]["total_transactions"] == 1


def test_xlsx_numeric_headings_become_text(tmp_path):
    path = write_xlsx(tmp_path / "numbers.xlsx", pd.DataFrame({2026: [1], "item": ["Unga"]}))

    assert read_column_names(path) == ["2026", "item"]


def test_read_sales_file_rejects_other_formats(tmp_path):
    path = tmp_path / "sales.xls"
    path.write_bytes(b"not really excel")

    with pytest.raises(ValueError, match="Use a .csv or .xlsx sales file"):
        read_sales_file(path)


def test_empty_xlsx_has_no_headings(tmp_path):
    path = write_xlsx(tmp_path / "empty.xlsx", pd.DataFrame())

    with pytest.raises(ValueError, match="no column headings"):
        read_column_names(path)


@pytest.mark.parametrize("name,expected", [("sales.csv", True), ("Sales.XLSX", True), ("sales.xls", False), ("sales.txt", False), ("", False)])
def test_is_supported_sales_file(name, expected):
    assert is_supported_sales_file(name) is expected


def test_revenue_by_item_ranks_by_revenue_not_quantity():
    df = pd.DataFrame({"item_name": ["Milk", "Unga", "Milk", "Bread"], "quantity_sold": [10, 3, 2, 1], "price": [70, 180, 70, 65]})

    top = revenue_by_item(df)

    assert list(top.index) == ["Milk", "Unga", "Bread"]
    assert list(top.values) == [840, 540, 65]


def test_revenue_by_item_keeps_top_five():
    df = pd.DataFrame({"item_name": list("ABCDEFG"), "quantity_sold": [1] * 7, "price": [7, 6, 5, 4, 3, 2, 1]})

    assert list(revenue_by_item(df).index) == list("ABCDE")


def test_revenue_by_item_empty():
    assert revenue_by_item(pd.DataFrame(columns=["item_name", "quantity_sold", "price"])).empty


def test_revenue_over_time_fills_quiet_days_with_zero(dated_csv):
    report = generate_sales_report(dated_csv, DATED_MAPPING, "Sale Date", (date(2026, 12, 14), date(2026, 12, 17)))

    grouping, points = report["revenue_over_time"]

    assert grouping == "day"
    assert points == [("14 Dec", 140.0), ("15 Dec", 0.0), ("16 Dec", 900.0), ("17 Dec", 330.0)]


def test_revenue_over_time_groups_long_ranges_by_month():
    df = pd.DataFrame({
        "quantity_sold": [1, 2, 3],
        "price": [100, 100, 100],
        "date": pd.to_datetime(["2026-10-05", "2026-10-20", "2026-12-01"]),
    })

    grouping, points = revenue_over_time(df)

    assert grouping == "month"
    assert points == [("Oct 2026", 300.0), ("Nov 2026", 0.0), ("Dec 2026", 300.0)]


def test_revenue_over_time_needs_a_date_column(tmp_path):
    # The sample file has a text column called "date"; without choosing it as the date column there's no trend.
    path = tmp_path / "sales.csv"
    path.write_text("transaction_id,item_name,quantity_sold,price,stock_on_hand,restock_level,date\nT1,Unga,1,180,5,10,2026-12-01\n", encoding="utf-8")

    report = generate_sales_report(path)

    assert report["revenue_over_time"] == ("day", [])
    assert list(report["top_items"].index) == ["Unga"]


def test_restock_list_puts_out_of_stock_first_then_least_left():
    low_stock = pd.DataFrame(
        {"stock_on_hand": [8, 0, 4, 6], "restock_level": [10, 5, 8, 10]},
        index=["Milk", "Bread", "Cooking Oil", "Sugar"],
    )

    rows = restock_list(low_stock)

    assert [row["item"] for row in rows] == ["Bread", "Cooking Oil", "Sugar", "Milk"]
    assert rows[0]["out_of_stock"]
    assert not rows[1]["out_of_stock"]


def test_restock_list_handles_zero_restock_level():
    low_stock = pd.DataFrame({"stock_on_hand": [0, 2], "restock_level": [0, 3]}, index=["Salt", "Rice"])

    assert [row["item"] for row in restock_list(low_stock)] == ["Salt", "Rice"]


def test_restock_list_empty():
    assert restock_list(pd.DataFrame(columns=["stock_on_hand", "restock_level"])) == []


def test_date_column_warning_only_for_dated_periods_without_a_date_column():
    from app.reporting import date_column_warning

    assert date_column_warning({"date_column": ""}, "All data") == ""
    assert date_column_warning({"date_column": "Date"}, "Today") == ""
    assert "\"Today\" will cover every sale" in date_column_warning({"date_column": ""}, "Today")
