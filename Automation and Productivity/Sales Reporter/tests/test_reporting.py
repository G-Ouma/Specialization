import pandas as pd
import pytest
from app.reporting import REQUIRED_COLUMNS

from app.reporting import (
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