import pytest
from PySide6.QtWidgets import QApplication

from app import config
from app.config import DEFAULT_CONFIG, needs_setup
from app.credentials import get_password
from app.gui import SalesReporterWindow
from app.reporting import guess_column_mapping, guess_date_column
from app.setup_wizard import SAMPLE_FILE, SetupWizard


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def write_csv(tmp_path, header, row):
    path = tmp_path / "shop_sales.csv"
    path.write_text(header + "\n" + row + "\n", encoding="utf-8")
    return path


def fill_business(wizard, name="Oludhe Retail"):
    wizard.business_name_input.setText(name)
    wizard.go_next()


# ----- needs_setup -----

def test_fresh_install_needs_setup():
    assert needs_setup(dict(DEFAULT_CONFIG))


def test_existing_users_are_not_sent_through_setup():
    assert not needs_setup({**DEFAULT_CONFIG, "business_name": "Oludhe Retail"})
    assert not needs_setup({**DEFAULT_CONFIG, "sender_email": "shop@gmail.com"})
    assert not needs_setup({**DEFAULT_CONFIG, "setup_complete": True})


# ----- column guessing -----

def test_guess_column_mapping_understands_common_headings():
    columns = ["Receipt No", "Product", "Qty", "Unit Price", "In Stock", "Reorder Level", "Sale Date"]

    mapping, unmatched = guess_column_mapping(columns)

    assert mapping == {
        "transaction_id": "Receipt No", "item_name": "Product", "quantity_sold": "Qty",
        "price": "Unit Price", "stock_on_hand": "In Stock", "restock_level": "Reorder Level",
    }
    assert unmatched == []
    assert guess_date_column(columns) == "Sale Date"


def test_guess_column_mapping_reports_what_it_cannot_match():
    mapping, unmatched = guess_column_mapping(["transaction_id", "item_name", "Amount", "Remaining"])

    assert mapping == {"transaction_id": "transaction_id", "item_name": "item_name"}
    assert unmatched == ["quantity_sold", "price", "stock_on_hand", "restock_level"]


def test_guess_column_mapping_uses_each_heading_once():
    mapping, _ = guess_column_mapping(["ID", "Name", "Stock", "Restock"])

    assert list(mapping.values()).count("Stock") == 1


# ----- wizard steps -----

def test_wizard_needs_a_business_name(app):
    wizard = SetupWizard()

    wizard.go_next()

    assert wizard.steps.currentIndex() == 0
    assert "business name" in wizard.error_label.text()


def test_wizard_starts_with_the_sample_file_and_explains_it(app):
    wizard = SetupWizard()

    assert wizard.sales_file_input.text() == SAMPLE_FILE
    assert "sample file" in wizard.file_summary.text()


def test_wizard_matches_columns_in_the_chosen_file(app, tmp_path):
    path = write_csv(tmp_path, "Receipt,Item,Qty,Price,Stock,Reorder At,Date", "R1,Unga,3,180,12,10,17/12/2026")
    wizard = SetupWizard()
    fill_business(wizard)

    wizard.choose_sales_file(str(path))
    wizard.go_next()

    assert wizard.steps.currentIndex() == 2
    assert wizard.unmatched_fields == []
    assert wizard.date_column == "Date"
    assert "All the columns" in wizard.file_summary.text()


def test_wizard_rejects_unreadable_files(app, tmp_path):
    wizard = SetupWizard()
    fill_business(wizard)

    wizard.choose_sales_file(str(tmp_path / "missing.csv"))
    wizard.go_next()

    assert wizard.steps.currentIndex() == 1
    assert "can't be found" in wizard.error_label.text()


def test_wizard_checks_email_only_when_filled_in(app):
    wizard = SetupWizard()
    fill_business(wizard)
    wizard.go_next()

    wizard.sender_input.setText("not-an-email")
    wizard.go_next()
    assert wizard.result() == 0
    assert "valid sender email" in wizard.error_label.text()

    wizard.sender_input.clear()
    wizard.go_next()
    assert wizard.title_label.text() == "Your morning email"
    assert not wizard.schedule_enabled_input.isEnabled()  # nowhere to send it yet
    wizard.go_next()
    assert wizard.result() == SetupWizard.DialogCode.Accepted
    assert config.load_config()["schedule_enabled"] is False


def test_finish_saves_settings_and_password(app, tmp_path, fake_keyring):
    path = write_csv(tmp_path, "Receipt,Item,Qty,Price,Stock,Reorder At", "R1,Unga,3,180,12,10")
    wizard = SetupWizard()
    wizard.currency_input.setCurrentText("UGX")
    fill_business(wizard, "Mama Mboga Shop")
    wizard.choose_sales_file(str(path))
    wizard.go_next()
    wizard.sender_input.setText("shop@gmail.com")
    wizard.recipient_input.setText("owner@example.com; manager@example.com")
    wizard.password_input.setText("abcd efgh ijkl mnop")
    wizard.go_next()
    wizard.daily_contents_input.setCurrentIndex(wizard.daily_contents_input.findData("both"))
    wizard.daily_combine_input.setCurrentIndex(1)
    wizard.schedule_time_input.setCurrentText("07:30")
    wizard.go_next()

    saved = config.load_config()
    assert wizard.result() == SetupWizard.DialogCode.Accepted
    assert saved["business_name"] == "Mama Mboga Shop"
    assert saved["currency"] == "UGX"
    assert saved["sales_file"] == str(path)
    assert saved["column_mapping"]["restock_level"] == "Reorder At"
    assert saved["recipient_email"] == "owner@example.com, manager@example.com"
    assert saved["setup_complete"] is True
    assert get_password("shop@gmail.com") == "abcd efgh ijkl mnop"
    assert not needs_setup(saved)
    assert saved["schedule_enabled"] is True
    assert saved["schedule_time"] == "07:30"
    assert saved["daily_contents"] == "both"
    assert saved["daily_combine"] is False


def test_skip_remembers_the_choice(app):
    wizard = SetupWizard()

    wizard.skip()

    saved = config.load_config()
    assert saved["setup_complete"] is True
    assert saved["business_name"] == DEFAULT_CONFIG["business_name"]


def test_back_button_returns_to_previous_step(app):
    wizard = SetupWizard()
    fill_business(wizard)

    assert not wizard.back_button.isHidden()
    wizard.go_back()

    assert wizard.steps.currentIndex() == 0
    assert wizard.back_button.isHidden()


# ----- main window -----

def test_window_opens_sales_data_when_columns_need_matching(app, tmp_path):
    path = write_csv(tmp_path, "Receipt,Item,Amount,Price,Stock,Reorder At", "R1,Unga,3,180,12,10")
    settings = config.load_config()
    settings.update(sales_file=str(path), business_name="Oludhe Retail", setup_complete=True)
    config.save_config(settings)
    window = SalesReporterWindow()

    window.settings_changed(["quantity_sold"])

    assert window.navigation.currentRow() == 2
    assert window.sales_data_page.sales_file_input.text() == str(path)
    assert "couldn't match" in window.sales_data_page.sales_file_status.text()
    assert window.business_settings_page.business_name_input.text() == "Oludhe Retail"
    window.close()


def test_morning_email_step_warns_when_the_file_has_no_dates(app, tmp_path):
    path = write_csv(tmp_path, "Item,Qty,Price,Stock,Reorder At", "Unga,3,180,12,10")
    wizard = SetupWizard()
    fill_business(wizard)
    wizard.choose_sales_file(str(path))
    wizard.go_next()
    wizard.sender_input.setText("shop@gmail.com")
    wizard.recipient_input.setText("owner@example.com")
    wizard.go_next()

    assert wizard.schedule_enabled_input.isEnabled()
    assert "no date column" in wizard.schedule_note.text()
    wizard.daily_contents_input.setCurrentIndex(wizard.daily_contents_input.findData("todo"))
    assert "no date column" not in wizard.schedule_note.text()
    assert not wizard.schedule_period_input.isEnabled()
