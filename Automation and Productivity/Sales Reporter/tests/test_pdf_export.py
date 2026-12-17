from datetime import datetime

import pandas as pd
import pytest
from PySide6.QtWidgets import QApplication

from app import config, history
from app.gui import SalesReporterWindow
from app.pages.report_history import ReportViewer
from app.pdf_export import generate_pdf_html, save_pdf, saved_message, suggested_file_name
from app.reporting import generate_sales_report

SAMPLE = config.BASE_DIR / "data" / "sales.csv"


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def sample_report():
    return generate_sales_report(SAMPLE)


def assert_is_pdf(path):
    data = path.read_bytes()
    assert data.startswith(b"%PDF-")
    assert len(data) > 1000


# ----- the print layout -----

def test_pdf_layout_has_summary_top_items_and_low_stock():
    html = generate_pdf_html(sample_report(), "KES", "Oludhe Retail", generated_at=datetime(2026, 12, 17, 9, 30))

    assert "Oludhe Retail Sales Report</h1>" in html
    assert "Generated 17 December 2026, 09:30" in html
    assert "KES 5,045.00" in html
    assert "KES 2,160.00" in html  # Unga, the top item
    # Low stock, most urgent first: Cooking Oil (4 of 8) before Sugar (6 of 10) before Milk (8 of 10).
    assert html.index("Cooking Oil</td>") < html.index("Sugar</td><td align='right'>6") < html.index("Milk</td><td align='right'>8")


def test_pdf_layout_escapes_names():
    report = sample_report()
    html = generate_pdf_html(report, "KES", "Mama & Sons <Shop>")

    assert "Mama &amp; Sons &lt;Shop&gt;" in html


def test_pdf_layout_empty_period():
    report = {
        "metrics": {"total_revenue": 0, "total_transactions": 0, "top_selling_item": "No sales", "top_selling_quantity": 0},
        "low_stock": pd.DataFrame(columns=["stock_on_hand", "restock_level"]),
        "top_items": pd.Series(dtype="float64"),
        "period": "17 December 2026",
    }

    html = generate_pdf_html(report)

    assert "No sales in this period." in html
    assert "All products are above their restock level." in html


@pytest.mark.parametrize("business,period,expected", [
    ("Oludhe Retail", "17 December 2026", "Oludhe Retail - Sales Report - 17 December 2026.pdf"),
    ("A/B: Shop?", "01 December 2026 to 17 December 2026", "A-B- Shop- - Sales Report - 01 December 2026 to 17 December 2026.pdf"),
    ("Oludhe Retail", "All sales in the file", "Oludhe Retail - Sales Report - 17 Dec 2026.pdf"),
])
def test_suggested_file_name_is_safe_for_windows(business, period, expected):
    assert suggested_file_name(business, period, today=datetime(2026, 12, 17)) == expected


# ----- writing the file -----

def test_save_pdf_writes_a_pdf(app, tmp_path):
    path = save_pdf(generate_pdf_html(sample_report()), tmp_path / "reports" / "report")

    assert path.name == "report.pdf"
    assert_is_pdf(path)


def test_saved_message_links_to_the_file(tmp_path):
    message = saved_message(tmp_path / "Shop report.pdf")

    assert "Saved Shop report.pdf." in message
    assert "href='file://" in message


# ----- buttons -----

def test_dashboard_exports_what_it_shows(app, tmp_path):
    window = SalesReporterWindow()
    dashboard = window.dashboard_page
    assert dashboard.export_pdf_button.isEnabled()

    dashboard.export_pdf(str(tmp_path / "dashboard.pdf"))

    assert_is_pdf(tmp_path / "dashboard.pdf")
    assert "Saved dashboard.pdf" in dashboard.send_status.text()
    window.close()


def test_dashboard_export_is_off_when_data_cannot_be_read(app, monkeypatch):
    monkeypatch.setattr("app.pages.dashboard.generate_sales_report", lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError(2, "gone", "sales.csv")))
    window = SalesReporterWindow()

    assert not window.dashboard_page.export_pdf_button.isEnabled()
    window.close()


def test_dashboard_reports_a_failed_save(app, monkeypatch, tmp_path):
    window = SalesReporterWindow()
    monkeypatch.setattr("app.pages.dashboard.save_pdf", lambda *a: (_ for _ in ()).throw(PermissionError(13, "denied", "report.pdf")))

    window.dashboard_page.export_pdf(str(tmp_path / "report.pdf"))

    assert window.dashboard_page.send_status.text().startswith("PDF not saved. Couldn't save the PDF")
    assert window.dashboard_page.send_status.property("tone") == "error"
    window.close()


def test_saved_report_exports_as_sent(app, tmp_path):
    report = {
        "sent_at": "2026-12-17T08:00:00", "status": history.SENT, "recipients": "owner@example.com",
        "subject": "Daily Sales Report - 17 December 2026", "error": "",
        "html": "<html><body><h2>Daily Sales Report</h2><p>Total Revenue: KES 5,045.00</p></body></html>",
    }
    viewer = ReportViewer(report)

    viewer.export_pdf(str(tmp_path / "saved.pdf"))

    assert_is_pdf(tmp_path / "saved.pdf")
    assert "Saved saved.pdf" in viewer.status.text()
