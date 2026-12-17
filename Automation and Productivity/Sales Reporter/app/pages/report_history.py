from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView, QDialog, QTextBrowser, QDialogButtonBox,
)

from app import history
from app.errors import friendly_error
from app.pdf_export import choose_pdf_path, save_pdf, saved_message
from app.theme import ERROR, page_heading, set_tone

FILTERS = {"All reports": None, "Sent": history.SENT, "Failed": history.FAILED}
HEADERS = ["Date", "Status", "Period", "Revenue", "Transactions", "Top item", "Low stock", "Recipients"]


def format_sent_at(value):
    try:
        return datetime.fromisoformat(value).strftime("%d %b %Y, %H:%M")
    except ValueError:
        return value


class ReportViewer(QDialog):
    """Shows a saved report email as it was sent."""

    def __init__(self, report, parent=None):
        super().__init__(parent)
        self.setWindowTitle(report["subject"] or "Saved report")
        self.resize(700, 600)

        layout = QVBoxLayout(self)
        details = f"{format_sent_at(report['sent_at'])} · {report['status'].capitalize()} · To: {report['recipients'] or '-'}"
        layout.addWidget(QLabel(details))
        if report["error"]:
            error = QLabel(f"Error: {report['error']}")
            error.setWordWrap(True)
            set_tone(error, "error")
            layout.addWidget(error)

        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(True)
        self.browser.setHtml(report["html"])
        self.browser.setObjectName("emailPreview")
        layout.addWidget(self.browser, 1)

        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setOpenExternalLinks(True)
        layout.addWidget(self.status)

        self.report = report
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.export_button = buttons.addButton("Export PDF", QDialogButtonBox.ButtonRole.ActionRole)
        self.export_button.clicked.connect(lambda: self.export_pdf())
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def export_pdf(self, path=None):
        """Save the email exactly as it was sent."""
        try:
            sent = datetime.fromisoformat(self.report["sent_at"]).strftime("%d %b %Y")
        except ValueError:
            sent = "saved"
        path = path or choose_pdf_path(self, f"Sales Report - sent {sent}.pdf")
        if not path:
            return
        try:
            saved = save_pdf(self.report["html"], path)
        except Exception as error:
            set_tone(self.status, "error")
            self.status.setText(f"PDF not saved. {friendly_error(error, 'save the PDF')}")
            return
        set_tone(self.status)
        self.status.setText(saved_message(saved))


class ReportHistoryPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.report_ids = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 25, 30, 25)
        layout.setSpacing(15)

        layout.addWidget(page_heading("Report History"))
        layout.addWidget(QLabel("Every report the app has tried to send, newest first. Double-click one to see the email."))

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Show"))
        self.filter_selector = QComboBox()
        self.filter_selector.addItems(FILTERS)
        self.filter_selector.currentTextChanged.connect(lambda _: self.refresh())
        controls.addWidget(self.filter_selector)
        controls.addStretch()
        self.open_button = QPushButton("Open Report")
        self.open_button.clicked.connect(self.open_selected)
        refresh_button = QPushButton("Refresh")
        refresh_button.clicked.connect(self.refresh)
        controls.addWidget(self.open_button)
        controls.addWidget(refresh_button)
        layout.addLayout(controls)

        self.table = QTableWidget(0, len(HEADERS))
        self.table.setHorizontalHeaderLabels(HEADERS)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.cellDoubleClicked.connect(lambda row, _: self.open_report(row))
        self.table.itemSelectionChanged.connect(self.update_open_button)
        layout.addWidget(self.table, 1)

        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        self.viewer = None
        self.refresh()

    def refresh(self):
        try:
            reports = history.list_reports(FILTERS[self.filter_selector.currentText()])
        except Exception as error:
            reports = []
            self.status.setText(f"Couldn't open the report history. {friendly_error(error, 'read the report history')}")
        else:
            if reports:
                self.status.setText(f"{len(reports)} report{'s' if len(reports) != 1 else ''}.")
            elif self.filter_selector.currentText() == "All reports":
                self.status.setText("No reports yet. Use Send Report Now on the Dashboard.")
            else:
                self.status.setText("No reports match this filter.")

        self.report_ids = [report["id"] for report in reports]
        self.table.setRowCount(len(reports))
        for row, report in enumerate(reports):
            values = [
                format_sent_at(report["sent_at"]),
                report["status"].capitalize(),
                report["period"],
                f"{report['currency']} {report['total_revenue']:,.2f}",
                f"{report['transactions']:,}",
                report["top_item"],
                str(report["low_stock_count"]),
                report["recipients"],
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (3, 4, 6):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if report["status"] == history.FAILED:
                    item.setToolTip(report["error"])
                    if column == 1:
                        item.setForeground(QColor(ERROR))
                elif column == 7:
                    item.setToolTip(value)
                self.table.setItem(row, column, item)

        self.update_open_button()

    def update_open_button(self):
        self.open_button.setEnabled(bool(self.table.selectionModel().selectedRows()))

    def open_selected(self):
        rows = self.table.selectionModel().selectedRows()
        if rows:
            self.open_report(rows[0].row())

    def open_report(self, row):
        report = history.get_report(self.report_ids[row])
        if report is None:
            self.status.setText("That report is no longer in the history.")
            self.refresh()
            return
        self.viewer = ReportViewer(report, self)
        self.viewer.show()
