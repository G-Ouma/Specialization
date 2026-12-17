"""Save a sales report as a PDF, using Qt's own renderer (no extra packages to install)."""

import re
from datetime import datetime
from html import escape
from pathlib import Path

from PySide6.QtCore import QMarginsF
from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument

from app.reporting import restock_list
from app.theme import ACCENT

GREEN = "#176B45"
LIGHT_ROW = "#F4F6F9"
BORDER = "#CBD5E1"


def format_quantity(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return escape(str(value))
    return f"{number:,.0f}" if number.is_integer() else f"{number:,.2f}"


def table(headers, rows, align_right=(), widths=None):
    """A simple striped table. Qt's renderer understands HTML attributes better than CSS, hence bgcolor."""
    widths = widths or [""] * len(headers)
    head = "".join(
        f"<th align='{'right' if index in align_right else 'left'}' bgcolor='{GREEN}' style='color: white;'"
        + (f" width='{widths[index]}'" if widths[index] else "")
        + f">{escape(header)}</th>"
        for index, header in enumerate(headers)
    )
    body = ""
    for number, row in enumerate(rows):
        shade = f" bgcolor='{LIGHT_ROW}'" if number % 2 else ""
        cells = "".join(
            f"<td align='{'right' if index in align_right else 'left'}'>{value}</td>" for index, value in enumerate(row)
        )
        body += f"<tr{shade}>{cells}</tr>"
    return (
        f"<table width='100%' cellspacing='0' cellpadding='7' border='1' style='border-collapse: collapse; border-color: {BORDER}; border-style: solid;'>"
        f"<tr>{head}</tr>{body}</table>"
    )


def generate_pdf_html(report, currency="KES", business_name="My Business", generated_at=None):
    """A print layout of the report: summary, top items and the full low-stock list."""
    metrics = report["metrics"]
    generated_at = generated_at or datetime.now()

    summary = table(
        ["Total Revenue", "Transactions", "Top-Selling Item", "Low-Stock Products"],
        [[
            f"<b>{escape(currency)} {metrics['total_revenue']:,.2f}</b>",
            f"<b>{metrics['total_transactions']:,}</b>",
            f"<b>{escape(str(metrics['top_selling_item']))}</b> ({format_quantity(metrics['top_selling_quantity'])} units)",
            f"<b>{len(report['low_stock'])}</b>",
        ]],
    )

    top_items = report.get("top_items")
    if top_items is not None and len(top_items):
        top_rows = [[str(rank), escape(str(item)), f"{escape(currency)} {value:,.2f}"] for rank, (item, value) in enumerate(top_items.items(), start=1)]
        top_section = table(["#", "Item", "Revenue"], top_rows, align_right=(2,), widths=["6%", "", "30%"])
    else:
        top_section = "<p>No sales in this period.</p>"

    low_rows = [
        [
            escape(row["item"]),
            format_quantity(row["stock_on_hand"]),
            format_quantity(row["restock_level"]),
            "<b style='color: #B91C1C;'>Out of stock</b>" if row["out_of_stock"] else "Low",
        ]
        for row in restock_list(report["low_stock"])
    ]
    low_section = table(["Item", "In Stock", "Restock Level", "Status"], low_rows, align_right=(1, 2)) if low_rows else "<p>All products are above their restock level.</p>"

    return f"""<html><head><meta charset="utf-8"><title>Sales Report - {escape(str(business_name))}</title></head>
<body style="font-family: Arial, sans-serif; color: #25364B; font-size: 10pt;">
<h1 style="color: {GREEN}; margin-top: 0; margin-bottom: 0;">{escape(str(business_name))} Sales Report</h1>
<p style="font-size: 12pt; margin-top: 4px; margin-bottom: 0;">Period: {escape(str(report.get('period', '')))}</p>
<p style="font-size: 8pt; color: #64748B; margin-top: 2px;">Generated {generated_at.strftime('%d %B %Y, %H:%M')}</p>
<h3 style="color: {GREEN};">Summary</h3>
{summary}
<h3 style="color: {GREEN};">Top Items by Revenue</h3>
{top_section}
<h3 style="color: {GREEN};">Low-Stock Products</h3>
{low_section}
<p style="color: #64748B; font-size: 8pt;"><br>Made with Daily Sales Reporter.</p>
</body></html>"""


def suggested_file_name(business_name, period, today=None):
    """A Windows-safe default name such as "Oludhe Retail - Sales Report - 17 Dec 2026.pdf"."""
    today = today or datetime.now()
    label = period if period and period != "All sales in the file" else today.strftime("%d %b %Y")
    name = f"{business_name} - Sales Report - {label}"
    return re.sub(r'[<>:"/\\|?*]+', "-", name).strip(" .") + ".pdf"


def choose_pdf_path(parent, file_name):
    """Ask where to save, starting in the Documents folder. Returns a path, or None if cancelled."""
    from PySide6.QtCore import QStandardPaths
    from PySide6.QtWidgets import QFileDialog

    documents = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    path, _ = QFileDialog.getSaveFileName(parent, "Save report as PDF", str(Path(documents) / file_name), "PDF files (*.pdf)")
    return path or None


def saved_message(path):
    """Status text with a link that opens the PDF."""
    url = Path(path).resolve().as_uri()
    return f"Saved {escape(Path(path).name)}. <a href='{url}' style='color: {ACCENT};'>Open PDF</a>"


def save_pdf(html, path):
    """Render HTML to an A4 PDF at path. Returns the path written."""
    path = Path(path)
    if path.suffix.lower() != ".pdf":
        path = path.with_suffix(".pdf")
    path.parent.mkdir(parents=True, exist_ok=True)

    writer = QPdfWriter(str(path))
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait, QMarginsF(15, 15, 15, 15), QPageLayout.Unit.Millimeter))
    writer.setResolution(300)
    writer.setTitle(re.search(r"<title>(.*?)</title>", html, re.S).group(1) if "<title>" in html else "Sales Report")
    writer.setCreator("Daily Sales Reporter")

    document = QTextDocument()
    document.setDocumentMargin(0)
    document.setHtml(html)
    # Leave the page size unset: print_() then lays the text out in points and scales it to the page.
    document.print_(writer)

    if not path.is_file() or path.stat().st_size == 0:
        raise OSError(f"The PDF could not be written to {path}.")
    return path
