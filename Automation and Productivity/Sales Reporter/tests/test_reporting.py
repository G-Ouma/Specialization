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
    generate_sales_report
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

    with pytest.raises(ValueError, match="Missing CSV columns"):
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
    with pytest.raises(ValueError, match="Missing CSV columns: Date"):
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
