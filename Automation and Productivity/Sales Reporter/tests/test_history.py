from datetime import datetime

import pytest

from app import history


METRICS = {"total_revenue": 5045, "total_transactions": 12, "top_selling_item": "Unga", "top_selling_quantity": 12}


def test_record_and_get_report():
    report_id = history.record_report(
        history.SENT, period="17 December 2026", recipients=["a@example.com", "b@example.com"],
        subject="Daily Sales Report - 17 December 2026", currency="KES", metrics=METRICS,
        low_stock_count=3, html="<p>Report</p>", sent_at=datetime(2026, 12, 17, 8, 30),
    )

    saved = history.get_report(report_id)

    assert saved["sent_at"] == "2026-12-17T08:30:00"
    assert saved["status"] == "sent"
    assert saved["recipients"] == "a@example.com, b@example.com"
    assert saved["total_revenue"] == 5045
    assert saved["transactions"] == 12
    assert saved["top_item"] == "Unga"
    assert saved["low_stock_count"] == 3
    assert saved["html"] == "<p>Report</p>"
    assert saved["error"] == ""


def test_list_reports_newest_first_and_without_html():
    history.record_report(history.SENT, metrics=METRICS, html="<p>old</p>", sent_at=datetime(2026, 12, 15, 8, 0))
    history.record_report(history.FAILED, error="Login failed.", sent_at=datetime(2026, 12, 17, 8, 0))
    history.record_report(history.SENT, metrics=METRICS, sent_at=datetime(2026, 12, 16, 8, 0))

    reports = history.list_reports()

    assert [report["sent_at"][:10] for report in reports] == ["2026-12-17", "2026-12-16", "2026-12-15"]
    assert "html" not in reports[0]
    assert reports[0]["error"] == "Login failed."


def test_list_reports_filters_by_status():
    history.record_report(history.SENT, metrics=METRICS)
    history.record_report(history.FAILED, error="Timed out.")

    assert [report["status"] for report in history.list_reports(history.FAILED)] == ["failed"]
    assert [report["status"] for report in history.list_reports(history.SENT)] == ["sent"]


def test_list_reports_is_empty_for_new_database():
    assert history.list_reports() == []
    assert history.get_report(1) is None


def test_record_report_rejects_unknown_status():
    with pytest.raises(ValueError, match="Status must be"):
        history.record_report("maybe")


def test_history_is_stored_in_the_configured_file(tmp_path):
    history.record_report(history.SENT)

    assert history.HISTORY_PATH.exists()
    assert history.HISTORY_PATH.parent == tmp_path


def test_old_history_in_app_folder_is_copied(monkeypatch, tmp_path):
    legacy = tmp_path / "app" / "report_history.db"
    legacy.parent.mkdir()
    monkeypatch.setattr(history, "HISTORY_PATH", legacy)
    history.record_report(history.SENT, metrics=METRICS, period="Old report")

    monkeypatch.setattr(history, "LEGACY_HISTORY_PATH", legacy)
    monkeypatch.setattr(history, "HISTORY_PATH", tmp_path / "appdata" / "report_history.db")

    assert [report["period"] for report in history.list_reports()] == ["Old report"]
    assert history.HISTORY_PATH.exists()
