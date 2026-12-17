"""The Dashboard's list of products at or below their restock level."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractItemView, QFrame, QHeaderView, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout

from app.reporting import restock_list
from app.theme import palette

HEADERS = ["Item", "In Stock", "Restock Level", "Status"]
VISIBLE_ROWS = 8


def format_quantity(value):
    """Whole numbers without a trailing .0; anything else as written."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{number:,.0f}" if number.is_integer() else f"{number:,.2f}"


class LowStockTable(QFrame):
    """A card listing low-stock products, most urgent first."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("metricCard")
        self.danger_color = palette("Light")["danger"]
        self.low_stock = None
        self.empty_message = ""

        layout = QVBoxLayout(self)
        title = QLabel("Low-Stock Products")
        title.setObjectName("metricTitle")
        layout.addWidget(title)

        self.table = QTableWidget(0, len(HEADERS))
        self.table.setHorizontalHeaderLabels(HEADERS)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setShowGrid(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.table)

        self.empty_label = QLabel()
        self.empty_label.setObjectName("metricTitle")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setWordWrap(True)
        self.empty_label.setMinimumHeight(60)
        layout.addWidget(self.empty_label)

        self.show_items(None)

    def show_items(self, low_stock, empty_message="All products are above their restock level."):
        self.low_stock, self.empty_message = low_stock, empty_message
        rows = restock_list(low_stock) if low_stock is not None else []
        self.table.setRowCount(len(rows))

        for row_index, row in enumerate(rows):
            status = "Out of stock" if row["out_of_stock"] else "Low"
            values = [row["item"], format_quantity(row["stock_on_hand"]), format_quantity(row["restock_level"]), status]
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                if column == 3 and row["out_of_stock"]:
                    cell.setForeground(QColor(self.danger_color))
                    font = cell.font()
                    font.setBold(True)
                    cell.setFont(font)
                self.table.setItem(row_index, column, cell)

        self.empty_label.setText(empty_message)
        self.table.setVisible(bool(rows))
        self.empty_label.setVisible(not rows)
        self.fit_height(len(rows))

    def apply_theme(self, colors):
        # Red text needs a lighter shade on the dark card to stay readable.
        self.danger_color = colors["danger"]
        self.show_items(self.low_stock, self.empty_message)

    def fit_height(self, row_count):
        """Grow with the list up to VISIBLE_ROWS rows, then scroll."""
        header_height = self.table.horizontalHeader().sizeHint().height()
        row_height = self.table.verticalHeader().defaultSectionSize()
        self.table.setFixedHeight(header_height + row_height * min(max(row_count, 1), VISIBLE_ROWS) + 4)

    def items(self):
        return [self.table.item(row, 0).text() for row in range(self.table.rowCount())]
