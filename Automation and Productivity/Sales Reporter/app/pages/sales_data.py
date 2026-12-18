from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel, QLineEdit, QComboBox, QPushButton, QFileDialog

from app.errors import friendly_error
from app.config import load_config, resolve_sales_file_path, save_config
from app.reporting import guess_date_column, read_column_names, is_supported_sales_file
from app.theme import page_heading

COLUMN_FIELDS = [
    ("transaction_id", "Transaction ID"),
    ("item_name", "Product Name"),
    ("quantity_sold", "Quantity Sold"),
    ("price", "Unit Price"),
    ("stock_on_hand", "Stock on Hand"),
    ("restock_level", "Restock Level"),
]
NO_DATE_COLUMN = "(No date column)"
FILE_FILTER = "Sales files (*.csv *.xlsx);;CSV files (*.csv);;Excel workbooks (*.xlsx)"


class SalesDataPage(QWidget):
    """Choose the sales file and match its columns to the fields the report needs."""

    settings_saved = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.addWidget(page_heading("Sales Data"))
        description = QLabel("Select the CSV or Excel (.xlsx) file containing your sales records, then match each field to a column heading. For Excel, the first sheet is used.")
        description.setWordWrap(True)
        layout.addWidget(description)

        self.save_sales_button = QPushButton("Save Sales Data Settings")
        self.save_sales_button.clicked.connect(self.save_sales_file)

        self.sales_file_input = QLineEdit()
        self.sales_file_input.setPlaceholderText("Select your sales file (.csv or .xlsx)")
        self.sales_file_input.textEdited.connect(self.mark_unsaved)
        browse_button = QPushButton("Browse")
        browse_button.clicked.connect(self.browse_sales_file)
        file_layout = QHBoxLayout()
        file_layout.addWidget(self.sales_file_input)
        file_layout.addWidget(browse_button)
        layout.addLayout(file_layout)

        self.column_selectors = {}
        for field, label in COLUMN_FIELDS:
            layout.addWidget(QLabel(label))
            selector = QComboBox()
            selector.setPlaceholderText("Select a column")
            selector.currentIndexChanged.connect(self.mark_unsaved)
            self.column_selectors[field] = selector
            layout.addWidget(selector)

        layout.addWidget(QLabel("Sale Date (optional, lets you report on Today, This week and so on)"))
        self.date_selector = QComboBox()
        self.date_selector.addItem(NO_DATE_COLUMN)
        self.date_selector.currentIndexChanged.connect(self.mark_unsaved)
        layout.addWidget(self.date_selector)

        layout.addWidget(self.save_sales_button)
        self.sales_file_status = QLabel("")
        self.sales_file_status.setWordWrap(True)
        layout.addWidget(self.sales_file_status)
        layout.addStretch()

        self.reload()

    def reload(self):
        """Show the saved sales file and column choices."""
        config = load_config()
        self.sales_file_input.setText(config.get("sales_file", ""))
        self.loaded_columns_path = None
        try:
            self.load_column_options(config.get("sales_file", ""))
        except Exception:
            pass
        self.save_sales_button.setEnabled(False)

    def mark_unsaved(self, *_):
        self.save_sales_button.setEnabled(True)

    def load_column_options(self, file_path, auto_match_date=False):
        """Fill each column dropdown with the file's headings and select the saved or matching one."""
        columns = read_column_names(resolve_sales_file_path(file_path))

        config = load_config()
        saved_mapping = config.get("column_mapping", {})
        for field, selector in self.column_selectors.items():
            selector.clear()
            selector.addItems(columns)
            choice = saved_mapping.get(field, "")
            if choice not in columns:
                choice = field if field in columns else ""
            selector.setCurrentIndex(columns.index(choice) if choice else -1)

        self.date_selector.clear()
        self.date_selector.addItems([NO_DATE_COLUMN] + columns)
        date_choice = config.get("date_column", "")
        if date_choice not in columns:
            date_choice = next((column for column in columns if "date" in column.lower()), "") if auto_match_date else ""
        self.date_selector.setCurrentText(date_choice or NO_DATE_COLUMN)

        self.loaded_columns_path = file_path
        return columns

    def no_date_hint(self, date_column, mapping):
        """After saving without a date column: say what that means, and suggest one if a heading looks like it."""
        if date_column:
            return ""
        columns = [self.date_selector.itemText(i) for i in range(1, self.date_selector.count())]
        likely = guess_date_column(columns, exclude=set(mapping.values()))
        hint = " No sale date column is chosen, so reports cover every sale in the file, whatever period you pick."
        if likely:
            hint += f" \"{likely}\" looks like it holds dates: choose it as the sale date column to report on Today or Yesterday."
        return hint

    def browse_sales_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Select Sales File", "", FILE_FILTER)
        if not file_path:
            return
        try:
            self.sales_file_input.setText(file_path)
            columns = self.load_column_options(file_path, auto_match_date=True)
            self.save_sales_button.setEnabled(True)
            self.sales_file_status.setText(f"Found {len(columns)} columns. Map each field to the correct heading.")
        except Exception as error:
            self.sales_file_status.setText(friendly_error(error))

    def save_sales_file(self):
        file_path = self.sales_file_input.text().strip()
        if not file_path or not is_supported_sales_file(file_path):
            self.sales_file_status.setText("Please select a .csv or .xlsx sales file.")
            return
        if not resolve_sales_file_path(file_path).is_file():
            self.sales_file_status.setText("The selected file does not exist.")
            return

        if file_path != self.loaded_columns_path:
            try:
                self.load_column_options(file_path, auto_match_date=True)
            except Exception as error:
                self.sales_file_status.setText(friendly_error(error))
                return

        mapping = {field: selector.currentText() for field, selector in self.column_selectors.items()}
        unmapped = [label for field, label in COLUMN_FIELDS if not mapping[field]]
        if unmapped:
            self.sales_file_status.setText(f"Select a column for: {', '.join(unmapped)}.")
            return

        date_column = "" if self.date_selector.currentText() == NO_DATE_COLUMN else self.date_selector.currentText()
        chosen = list(mapping.values()) + ([date_column] if date_column else [])
        duplicates = sorted({column for column in chosen if chosen.count(column) > 1})
        if duplicates:
            self.sales_file_status.setText(f"Each field needs its own column. Used more than once: {', '.join(duplicates)}.")
            return

        config = load_config()
        config["sales_file"] = file_path
        config["column_mapping"] = mapping
        config["date_column"] = date_column
        try:
            save_config(config)
        except Exception as error:
            self.sales_file_status.setText(friendly_error(error, "save your settings"))
            return

        self.sales_file_status.setText("Sales data settings saved successfully." + self.no_date_hint(date_column, mapping))
        self.save_sales_button.setEnabled(False)
        self.settings_saved.emit()
