import pandas as pd

from app.report_template import generate_html_report, generate_text_report


def test_generate_html_report():
    metrics = {
        "total_revenue": 5045,
        "total_transactions": 12,
        "top_selling_item": "Unga",
        "top_selling_quantity": 12
    }

    low_stock = pd.DataFrame(
        {"stock_on_hand": [8], "restock_level": [10]},
        index=["Milk"]
    )

    html = generate_html_report(metrics, low_stock)

    assert "KES 5,045.00" in html
    assert "12" in html
    assert "Unga" in html
    assert "Milk" in html
    assert "8" in html
    assert "10" in html


def test_generate_html_report_without_low_stock():
    metrics = {
        "total_revenue": 1000,
        "total_transactions": 5,
        "top_selling_item": "Rice",
        "top_selling_quantity": 8
    }

    low_stock = pd.DataFrame(columns=["stock_on_hand", "restock_level"])

    html = generate_html_report(metrics, low_stock)

    assert "No items require restocking." in html


def test_generate_html_report_custom_currency():
    metrics = {
        "total_revenue": 2500,
        "total_transactions": 3,
        "top_selling_item": "Rice",
        "top_selling_quantity": 5
    }

    low_stock = pd.DataFrame(columns=["stock_on_hand", "restock_level"])

    html = generate_html_report(metrics, low_stock, currency="USD")

    assert "USD 2,500.00" in html


def test_html_escapes_product_names():
    metrics = {
        "total_revenue": 1000,
        "total_transactions": 1,
        "top_selling_item": "<script>alert('test')</script>",
        "top_selling_quantity": 1
    }

    low_stock = pd.DataFrame(
        {"stock_on_hand": [2], "restock_level": [5]},
        index=["<img src=x onerror=alert(1)>"]
    )

    html = generate_html_report(metrics, low_stock)

    assert "<script>" not in html
    assert "<img" not in html
    assert "&lt;script&gt;" in html
    assert "&lt;img" in html


def test_generate_html_report_includes_business_name():
    metrics = {"total_revenue": 5000, "total_transactions": 10, "top_selling_item": "Unga", "top_selling_quantity": 20}

    html = generate_html_report(metrics, pd.DataFrame(), business_name="Ouma Stores")

    assert "Ouma Stores" in html


def test_generate_html_report_escapes_business_name():
    metrics = {"total_revenue": 5000, "total_transactions": 10, "top_selling_item": "Unga", "top_selling_quantity": 20}

    html = generate_html_report(metrics, pd.DataFrame(), business_name="<script>alert('test')</script>")

    assert "<script>" not in html
    assert "&lt;script&gt;" in html

def test_generate_html_report_shows_top_item_quantity():
    metrics = {"total_revenue": 100, "total_transactions": 2, "top_selling_item": "Unga", "top_selling_quantity": 7}

    html = generate_html_report(metrics, pd.DataFrame(columns=["stock_on_hand", "restock_level"]))

    assert "Unga (7 units)" in html


def test_generate_html_report_shows_period():
    metrics = {"total_revenue": 100, "total_transactions": 2, "top_selling_item": "Unga", "top_selling_quantity": 7}

    html = generate_html_report(metrics, pd.DataFrame(columns=["stock_on_hand", "restock_level"]), period="17 December 2026")

    assert "Period: 17 December 2026" in html


def test_generate_text_report_matches_html_content():
    metrics = {"total_revenue": 5045, "total_transactions": 12, "top_selling_item": "Unga", "top_selling_quantity": 12}
    low_stock = pd.DataFrame({"stock_on_hand": [8], "restock_level": [10]}, index=["Milk"])

    text = generate_text_report(metrics, low_stock, "KES", "Ouma Stores", "17 December 2026")

    assert "Ouma Stores" in text
    assert "Period: 17 December 2026" in text
    assert "Total Revenue: KES 5,045.00" in text
    assert "Top Selling Item: Unga (12 units)" in text
    assert "- Milk: 8 in stock (restock at 10)" in text
    assert "<" not in text


def test_generate_text_report_without_low_stock():
    metrics = {"total_revenue": 0, "total_transactions": 0, "top_selling_item": "No sales", "top_selling_quantity": 0}

    text = generate_text_report(metrics, pd.DataFrame(columns=["stock_on_hand", "restock_level"]))

    assert "No items require restocking." in text


def test_html_report_is_a_complete_document():
    metrics = {"total_revenue": 1, "total_transactions": 1, "top_selling_item": "Unga", "top_selling_quantity": 1}

    html = generate_html_report(metrics, pd.DataFrame(columns=["stock_on_hand", "restock_level"]))

    assert html.startswith("<!DOCTYPE html>")
    assert '<meta charset="utf-8">' in html
