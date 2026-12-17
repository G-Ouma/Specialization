import zipfile

import keyring.errors
import pytest

from app.errors import friendly_error
from app.report_job import send_report_now
from app.reporting import generate_sales_report

HEADER = "transaction_id,item_name,quantity_sold,price,stock_on_hand,restock_level\n"


def write(tmp_path, name, text, encoding="utf-8"):
    path = tmp_path / name
    path.write_bytes(text.encode(encoding))
    return path


def message_for(path):
    with pytest.raises(Exception) as caught:
        generate_sales_report(path)
    return friendly_error(caught.value)


# ----- friendly_error -----

def test_missing_file_names_the_file_and_the_fix():
    message = friendly_error(FileNotFoundError(2, "No such file or directory", r"C:\Shop\sales.csv"))

    assert "sales.csv" in message
    assert "Sales Data page" in message
    assert "Errno" not in message


def test_locked_file_mentions_excel_when_reading():
    message = friendly_error(PermissionError(13, "Permission denied", "sales.xlsx"))

    assert "open in Excel" in message


def test_locked_file_when_saving_says_what_failed():
    message = friendly_error(PermissionError(13, "Permission denied", "config.json"), "save your settings")

    assert message.startswith("Couldn't save your settings")


def test_damaged_spreadsheet():
    assert "Save As" in friendly_error(zipfile.BadZipFile("File is not a zip file"))


def test_password_store_unavailable():
    message = friendly_error(keyring.errors.NoKeyringError("no backend"), "save the App Password")

    assert "Credential Manager" in message


def test_our_own_messages_pass_through():
    assert friendly_error(ValueError("Business name is required.")) == "Business name is required."


def test_anything_else_is_still_readable():
    message = friendly_error(RuntimeError("boom"))

    assert "Something unexpected went wrong (boom)" in message


# ----- sales file problems -----

def test_missing_sales_file(tmp_path):
    assert "Can't find nope.csv" in message_for(tmp_path / "nope.csv")


def test_empty_sales_file(tmp_path):
    assert "The sales file is empty" in message_for(write(tmp_path, "empty.csv", ""))


def test_fake_excel_file(tmp_path):
    assert "can't be read as a spreadsheet" in message_for(write(tmp_path, "fake.xlsx", "hello"))


def test_text_in_a_number_column_names_the_column_and_row(tmp_path):
    path = write(tmp_path, "sales.csv", HEADER + "T1,Unga,3,180,12,10\nT2,Milk,three,70,8,10\n")

    message = message_for(path)

    assert message == (
        "The Quantity Sold column ('quantity_sold') should only hold numbers, but row 3 has \"three\". "
        "Fix that cell in your sales file and refresh."
    )


def test_missing_product_name_names_the_row(tmp_path):
    path = write(tmp_path, "sales.csv", HEADER + "T1,Unga,3,180,12,10\nT2,,1,70,8,10\n")

    assert message_for(path) == "Row 3 of the sales file has no Product Name. Fill it in and refresh."


def test_headings_but_no_sales(tmp_path):
    assert "no sales yet" in message_for(write(tmp_path, "sales.csv", HEADER))


# ----- files that used to fail and now just work -----

def test_csv_saved_by_excel_in_windows_encoding(tmp_path):
    path = write(tmp_path, "sales.csv", HEADER + "T1,Café Latté,2,180,12,10\n", encoding="cp1252")

    report = generate_sales_report(path)

    assert report["metrics"]["top_selling_item"] == "Café Latté"


def test_csv_with_excel_utf8_marker(tmp_path):
    path = write(tmp_path, "sales.csv", "\ufeff" + HEADER + "T1,Unga,2,180,12,10\n")

    assert generate_sales_report(path)["metrics"]["total_revenue"] == 360


def test_prices_with_thousands_commas(tmp_path):
    path = write(tmp_path, "sales.csv", HEADER + 'T1,Gas cylinder,2,"3,400",5,3\n')

    assert generate_sales_report(path)["metrics"]["total_revenue"] == 6800


# ----- sending -----

def test_send_reports_a_missing_sales_file_as_a_file_problem(tmp_path, monkeypatch):
    sales = write(tmp_path, "sales.csv", HEADER + "T1,Unga,2,180,12,10\n")
    settings = {
        "business_name": "Shop", "sales_file": str(sales), "currency": "KES",
        "sender_email": "shop@gmail.com", "recipient_email": "owner@example.com",
        "smtp_host": "smtp.gmail.com", "smtp_port": 587, "smtp_username": "", "smtp_security": "STARTTLS",
        "date_column": "", "report_period": "All data",
        "column_mapping": {field: field for field in ["transaction_id", "item_name", "quantity_sold", "price", "stock_on_hand", "restock_level"]},
    }
    # Validation passes, then the file disappears before the report is built.
    monkeypatch.setattr("app.report_job.generate_sales_report", lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError(2, "gone", str(sales))))

    with pytest.raises(ValueError, match="Can't find sales.csv"):
        send_report_now(settings)
