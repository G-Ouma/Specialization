import json
import pytest

from app import config
from app.config import DEFAULT_CONFIG, validate_config


def test_load_config_creates_default_config(tmp_path, monkeypatch):
    config_path = tmp_path / "config.json"
    monkeypatch.setattr(config, "CONFIG_PATH", config_path)

    result = config.load_config()

    assert result["business_name"] == "My Business"
    assert result["currency"] == "KES"
    assert config_path.exists()


def test_save_and_load_config(tmp_path, monkeypatch):
    config_path = tmp_path / "config.json"
    monkeypatch.setattr(config, "CONFIG_PATH", config_path)

    settings = {
        "business_name": "Test Store",
        "sales_file": "data/test.csv",
        "currency": "USD",
        "sender_email": "sender@example.com",
        "recipient_email": "recipient@example.com"
    }

    config.save_config(settings)
    result = config.load_config()

    assert result == {**config.DEFAULT_CONFIG, **settings}
    assert not config_path.with_suffix(".tmp").exists()


def test_load_config_preserves_existing_settings(tmp_path, monkeypatch):
    config_path = tmp_path / "config.json"
    monkeypatch.setattr(config, "CONFIG_PATH", config_path)

    config_path.write_text(
        json.dumps({"business_name": "My Shop"}),
        encoding="utf-8"
    )

    result = config.load_config()

    assert result["business_name"] == "My Shop"
    assert result["currency"] == "KES"
    assert result["recipient_email"] == ""


def test_validate_config_accepts_valid_settings(tmp_path):
    sales_file = tmp_path / "sales.csv"
    sales_file.write_text("transaction_id,item_name\nT001,Unga", encoding="utf-8")

    settings = {
        "business_name": "My Store",
        "sales_file": str(sales_file),
        "currency": "KES",
        "sender_email": "sender@example.com",
        "recipient_email": "recipient@example.com",
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
        "smtp_security": "STARTTLS",
        "column_mapping": DEFAULT_CONFIG["column_mapping"]
    }

    assert config.validate_config(settings) == []


def test_validate_config_rejects_missing_business_name():
    settings = {
        **config.DEFAULT_CONFIG,
        "business_name": " "
    }

    errors = config.validate_config(settings)

    assert "Business name is required." in errors


def test_validate_config_rejects_invalid_emails(tmp_path):
    sales_file = tmp_path / "sales.csv"
    sales_file.write_text("transaction_id,item_name\nT001,Unga", encoding="utf-8")

    settings = {
        **config.DEFAULT_CONFIG,
        "sales_file": str(sales_file),
        "sender_email": "invalid-email",
        "recipient_email": "another-invalid-email"
    }

    errors = config.validate_config(settings)

    assert len(errors) == 2
    assert "Invalid sender email." in errors
    assert "Invalid recipient email." in errors


def test_validate_config_accepts_existing_csv(tmp_path):
    sales_file = tmp_path / "sales.csv"
    sales_file.write_text("transaction_id,item_name\nT001,Unga", encoding="utf-8")

    settings = {
        **config.DEFAULT_CONFIG,
        "sales_file": str(sales_file),
        "sender_email": "sender@example.com",
        "recipient_email": "recipient@example.com"
    }

    assert config.validate_config(settings) == []


def test_validate_config_rejects_missing_csv(tmp_path):
    settings = {
        **config.DEFAULT_CONFIG,
        "sales_file": str(tmp_path / "missing.csv"),
        "sender_email": "sender@example.com",
        "recipient_email": "recipient@example.com"
    }

    errors = config.validate_config(settings)

    assert "Sales file does not exist." in errors


def test_validate_config_rejects_missing_column_mapping(tmp_path):
    sales_file = tmp_path / "sales.csv"
    sales_file.write_text("item_name\nUnga", encoding="utf-8")
    settings = {**DEFAULT_CONFIG, "sales_file": str(sales_file), "column_mapping": DEFAULT_CONFIG["column_mapping"].copy()}
    settings["column_mapping"].pop("price")

    errors = validate_config(settings)

    assert "Missing column mappings: price" in errors


def test_validate_config_rejects_duplicate_column_mappings(tmp_path):
    sales_file = tmp_path / "sales.csv"
    sales_file.write_text("item_name\nUnga", encoding="utf-8")
    settings = {**DEFAULT_CONFIG, "sales_file": str(sales_file), "column_mapping": DEFAULT_CONFIG["column_mapping"].copy()}
    settings["column_mapping"]["item_name"] = "transaction_id"

    errors = validate_config(settings)

    assert "Duplicate CSV column mappings are not allowed." in errors


def test_validate_config_rejects_empty_column_mapping(tmp_path):
    sales_file = tmp_path / "sales.csv"
    sales_file.write_text("item_name\nUnga", encoding="utf-8")
    settings = {**DEFAULT_CONFIG, "sales_file": str(sales_file), "column_mapping": DEFAULT_CONFIG["column_mapping"].copy()}
    settings["column_mapping"]["price"] = " "

    errors = validate_config(settings)

    assert "Column mapping names cannot be empty." in errors


def test_validate_config_rejects_missing_column_mapping(tmp_path):
    sales_file = tmp_path / "sales.csv"
    sales_file.write_text("transaction_id,item_name\nT001,Unga", encoding="utf-8")

    settings = {
        **DEFAULT_CONFIG,
        "sales_file": str(sales_file),
        "sender_email": "sender@example.com",
        "recipient_email": "recipient@example.com",
        "column_mapping": dict(DEFAULT_CONFIG["column_mapping"])
    }
    settings["column_mapping"].pop("price")

    errors = config.validate_config(settings)

    assert any("Missing column mappings: price" in error for error in errors)


def test_validate_config_rejects_duplicate_column_mappings(tmp_path):
    sales_file = tmp_path / "sales.csv"
    sales_file.write_text("transaction_id,item_name\nT001,Unga", encoding="utf-8")

    settings = {
        **DEFAULT_CONFIG,
        "sales_file": str(sales_file),
        "sender_email": "sender@example.com",
        "recipient_email": "recipient@example.com",
        "column_mapping": dict(DEFAULT_CONFIG["column_mapping"])
    }
    settings["column_mapping"]["item_name"] = "transaction_id"

    errors = config.validate_config(settings)

    assert "Duplicate CSV column mappings are not allowed." in errors


def test_validate_config_rejects_empty_column_mapping_names(tmp_path):
    sales_file = tmp_path / "sales.csv"
    sales_file.write_text("transaction_id,item_name\nT001,Unga", encoding="utf-8")

    settings = {
        **DEFAULT_CONFIG,
        "sales_file": str(sales_file),
        "sender_email": "sender@example.com",
        "recipient_email": "recipient@example.com",
        "column_mapping": dict(DEFAULT_CONFIG["column_mapping"])
    }
    settings["column_mapping"]["price"] = " "

    errors = config.validate_config(settings)

    assert "Column mapping names cannot be empty." in errors


def test_validate_config_rejects_empty_smtp_host(tmp_path):
    sales_file = tmp_path / "sales.csv"
    sales_file.write_text("transaction_id,item_name\nT001,Unga", encoding="utf-8")
    settings = {**DEFAULT_CONFIG, "sales_file": str(sales_file), "sender_email": "sender@example.com", "recipient_email": "recipient@example.com", "column_mapping": dict(DEFAULT_CONFIG["column_mapping"]), "smtp_host": ""}

    errors = config.validate_config(settings)

    assert "SMTP host is required." in errors


def test_validate_config_rejects_invalid_smtp_port(tmp_path):
    sales_file = tmp_path / "sales.csv"
    sales_file.write_text("transaction_id,item_name\nT001,Unga", encoding="utf-8")
    settings = {**DEFAULT_CONFIG, "sales_file": str(sales_file), "sender_email": "sender@example.com", "recipient_email": "recipient@example.com", "column_mapping": dict(DEFAULT_CONFIG["column_mapping"]), "smtp_port": 70000}

    errors = config.validate_config(settings)

    assert "SMTP port must be between 1 and 65535." in errors


def test_validate_config_rejects_invalid_smtp_security(tmp_path):
    sales_file = tmp_path / "sales.csv"
    sales_file.write_text("transaction_id,item_name\nT001,Unga", encoding="utf-8")
    settings = {**DEFAULT_CONFIG, "sales_file": str(sales_file), "sender_email": "sender@example.com", "recipient_email": "recipient@example.com", "column_mapping": dict(DEFAULT_CONFIG["column_mapping"]), "smtp_security": "NONE"}

    errors = config.validate_config(settings)

    assert "SMTP security must be STARTTLS or SSL." in errors


def test_resolve_sales_file_path_relative():
    from app.config import BASE_DIR, resolve_sales_file_path

    assert resolve_sales_file_path("data/sales.csv") == BASE_DIR / "data/sales.csv"


def test_resolve_sales_file_path_absolute(tmp_path):
    from app.config import resolve_sales_file_path

    assert resolve_sales_file_path(str(tmp_path)) == tmp_path


def test_load_config_fills_missing_smtp_settings(tmp_path, monkeypatch):
    from app.config import load_config, DEFAULT_CONFIG
    import json
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"business_name": "Test Business"}), encoding="utf-8")
    monkeypatch.setattr("app.config.CONFIG_PATH", config_path)

    config = load_config()

    assert config["business_name"] == "Test Business"
    assert config["smtp_host"] == DEFAULT_CONFIG["smtp_host"]
    assert config["smtp_port"] == DEFAULT_CONFIG["smtp_port"]


def test_load_config_preserves_partial_column_mapping(tmp_path, monkeypatch):
    from app.config import load_config, DEFAULT_CONFIG
    import json
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"column_mapping": {"item_name": "Product"}}), encoding="utf-8")
    monkeypatch.setattr("app.config.CONFIG_PATH", config_path)

    config = load_config()

    assert config["column_mapping"]["item_name"] == "Product"
    assert config["column_mapping"]["transaction_id"] == DEFAULT_CONFIG["column_mapping"]["transaction_id"]


def test_load_config_rejects_invalid_json(tmp_path, monkeypatch):
    from app.config import load_config
    config_path = tmp_path / "config.json"
    config_path.write_text('{"business_name": "Test"', encoding="utf-8")
    monkeypatch.setattr("app.config.CONFIG_PATH", config_path)

    with pytest.raises(ValueError, match="Configuration file contains invalid JSON"):
        load_config()


def test_load_config_rejects_invalid_column_mapping(tmp_path, monkeypatch):
    from app.config import load_config
    import json

    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"column_mapping": "item_name"}), encoding="utf-8")
    monkeypatch.setattr("app.config.CONFIG_PATH", config_path)

    with pytest.raises(ValueError, match="Column mapping must be a JSON object"):
        load_config()


def test_validate_config_rejects_non_string_business_name():
    test_config = {**DEFAULT_CONFIG, "column_mapping": DEFAULT_CONFIG["column_mapping"].copy(), "business_name": None}
    assert "Business name is required." in validate_config(test_config)


def test_validate_config_rejects_non_string_currency():
    test_config = {**DEFAULT_CONFIG, "column_mapping": DEFAULT_CONFIG["column_mapping"].copy(), "currency": None}
    assert "Currency is required." in validate_config(test_config)


def test_validate_config_rejects_non_dictionary_column_mapping():
    test_config = {**DEFAULT_CONFIG, "column_mapping": "item_name"}
    assert "Column mapping must be a JSON object." in validate_config(test_config)


def make_valid_settings(tmp_path):
    sales_file = tmp_path / "sales.csv"
    sales_file.write_text("transaction_id,item_name\nT001,Unga", encoding="utf-8")
    return {**DEFAULT_CONFIG, "sales_file": str(sales_file), "sender_email": "sender@example.com", "recipient_email": "recipient@example.com"}


@pytest.mark.parametrize("invalid_value", [None, 123, [], {}])
def test_validate_config_rejects_non_string_column_mapping_values(invalid_value):
    mapping = DEFAULT_CONFIG["column_mapping"].copy()
    mapping["item_name"] = invalid_value
    settings = {**DEFAULT_CONFIG, "column_mapping": mapping}

    errors = validate_config(settings)

    assert "Column mapping names cannot be empty." in errors


@pytest.mark.parametrize("invalid_port", [0, -1, 65536, True, False, "587", None])
def test_validate_config_rejects_invalid_smtp_ports(invalid_port):
    settings = {**DEFAULT_CONFIG, "smtp_port": invalid_port}

    errors = validate_config(settings)

    assert "SMTP port must be between 1 and 65535." in errors


@pytest.mark.parametrize("security", ["starttls", "ssl", " STARTTLS ", " SSL "])
def test_validate_config_accepts_valid_smtp_security_variations(tmp_path, security):
    settings = {**make_valid_settings(tmp_path), "smtp_security": security}
    assert validate_config(settings) == []


def test_validate_config_accepts_empty_smtp_username(tmp_path):
    settings = {**make_valid_settings(tmp_path), "smtp_username": ""}

    assert validate_config(settings) == []


def test_validate_config_rejects_non_string_smtp_username():
    settings = {**DEFAULT_CONFIG, "smtp_username": None}

    errors = validate_config(settings)

    assert "SMTP username must be text." in errors


def test_validate_config_rejects_non_dictionary_config():
    assert "Configuration must be a JSON object." in validate_config(None)

def test_validate_config_accepts_several_recipients(tmp_path):
    settings = {**make_valid_settings(tmp_path), "recipient_email": "owner@example.com, manager@example.com; clerk@example.com"}

    assert config.validate_config(settings) == []


@pytest.mark.parametrize("recipients", ["", " , ", "owner@example.com, not-an-email"])
def test_validate_config_rejects_bad_recipient_lists(tmp_path, recipients):
    settings = {**make_valid_settings(tmp_path), "recipient_email": recipients}

    assert "Invalid recipient email." in config.validate_config(settings)


def test_parse_recipients_splits_and_trims():
    assert config.parse_recipients(" a@example.com ;b@example.com,, ") == ["a@example.com", "b@example.com"]


def test_validate_config_rejects_date_column_used_for_another_field(tmp_path):
    settings = {**make_valid_settings(tmp_path), "date_column": "item_name"}

    assert "The date column cannot also be used for another field." in config.validate_config(settings)


def test_validate_config_rejects_unknown_report_period(tmp_path):
    settings = {**make_valid_settings(tmp_path), "report_period": "Last decade"}

    assert any(error.startswith("Report period must be one of") for error in config.validate_config(settings))


def test_load_config_adds_date_defaults(tmp_path, monkeypatch):
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"business_name": "Old Config"}), encoding="utf-8")
    monkeypatch.setattr(config, "CONFIG_PATH", config_path)

    loaded = config.load_config()

    assert loaded["date_column"] == ""
    assert loaded["report_period"] == "All data"


def test_data_dir_defaults_to_user_app_data(monkeypatch):
    monkeypatch.delenv("SALES_REPORTER_DATA_DIR", raising=False)

    data_dir = config.get_data_dir()

    assert data_dir.name == "SalesReporter"
    assert data_dir != config.BASE_DIR


def test_data_dir_can_be_overridden(monkeypatch, tmp_path):
    monkeypatch.setenv("SALES_REPORTER_DATA_DIR", str(tmp_path / "usb"))

    assert config.get_data_dir() == tmp_path / "usb"


def test_save_config_creates_missing_data_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CONFIG_PATH", tmp_path / "new" / "folder" / "config.json")

    config.save_config({"business_name": "Ouma Stores"})

    assert json.loads((tmp_path / "new" / "folder" / "config.json").read_text())["business_name"] == "Ouma Stores"


def test_old_config_in_app_folder_is_copied_once(monkeypatch, tmp_path):
    legacy = tmp_path / "app" / "config.json"
    legacy.parent.mkdir()
    legacy.write_text(json.dumps({"business_name": "Old Settings"}), encoding="utf-8")
    monkeypatch.setattr(config, "LEGACY_CONFIG_PATH", legacy)
    monkeypatch.setattr(config, "CONFIG_PATH", tmp_path / "appdata" / "config.json")

    assert config.load_config()["business_name"] == "Old Settings"
    assert legacy.exists()

    legacy.write_text(json.dumps({"business_name": "Changed Later"}), encoding="utf-8")
    assert config.load_config()["business_name"] == "Old Settings"


def test_copy_legacy_file_does_not_overwrite(tmp_path):
    old, new = tmp_path / "old.txt", tmp_path / "new.txt"
    old.write_text("old")
    new.write_text("new")

    assert config.copy_legacy_file(old, new) is False
    assert new.read_text() == "new"
    assert config.copy_legacy_file(tmp_path / "missing.txt", tmp_path / "other.txt") is False


def test_broken_settings_are_set_aside_so_the_app_can_start():
    config.CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    config.CONFIG_PATH.write_text("{ not json", encoding="utf-8")

    backup = config.set_aside_broken_config()

    assert backup.name.startswith("config.broken-")
    assert backup.read_text(encoding="utf-8") == "{ not json"
    assert config.load_config() == config.DEFAULT_CONFIG


def test_good_settings_are_left_alone():
    config.save_config({**config.DEFAULT_CONFIG, "business_name": "Oludhe Retail"})

    assert config.set_aside_broken_config() is None
    assert config.load_config()["business_name"] == "Oludhe Retail"


def test_sender_display_name():
    from app.config import SENDER_NAME_MAX, sender_display_name

    assert sender_display_name({"business_name": "Oludhe Retail", "sender_name": ""}) == "Oludhe Retail Reports"
    assert sender_display_name({"business_name": "Oludhe Retail"}) == "Oludhe Retail Reports"
    assert sender_display_name({"business_name": "X", "sender_name": "Gerald at\r\nOludhe"}) == "Gerald at Oludhe"
    assert len(sender_display_name({"business_name": "X", "sender_name": "A" * 200})) == SENDER_NAME_MAX
