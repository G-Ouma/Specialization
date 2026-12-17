from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QLineEdit, QComboBox, QPushButton

from app import config as config_module
from app.errors import friendly_error
from app.config import load_config, save_config
from app.theme import ACCENT, page_heading

CURRENCIES = ["KES", "USD", "EUR", "GBP", "TZS", "UGX", "ZAR"]


class BusinessSettingsPage(QWidget):
    """Business name and reporting currency."""

    settings_saved = Signal()
    setup_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 25, 30, 25)
        layout.setSpacing(15)
        layout.addWidget(page_heading("Business Settings"))
        layout.addWidget(QLabel("Configure your business information and reporting currency."))

        layout.addWidget(QLabel("Business Name"))
        self.business_name_input = QLineEdit()
        self.business_name_input.setPlaceholderText("Enter your business name")
        layout.addWidget(self.business_name_input)

        layout.addWidget(QLabel("Reporting Currency"))
        self.currency_input = QComboBox()
        self.currency_input.addItems(CURRENCIES)
        layout.addWidget(self.currency_input)

        save_button = QPushButton("Save Business Settings")
        save_button.clicked.connect(self.save_settings)
        layout.addWidget(save_button)

        self.status = QLabel()
        layout.addWidget(self.status)
        layout.addStretch()

        setup_button = QPushButton("Run Setup Wizard Again")
        setup_button.setObjectName("linkButton")
        setup_button.setFlat(True)
        setup_button.clicked.connect(self.setup_requested)
        layout.addWidget(setup_button, 0, Qt.AlignmentFlag.AlignLeft)

        self.data_folder_label = QLabel(f"Settings and report history are saved in: {config_module.CONFIG_PATH.parent}")
        self.data_folder_label.setWordWrap(True)
        self.data_folder_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.data_folder_label.setObjectName("metricTitle")
        layout.addWidget(self.data_folder_label)

        self.load_settings()

    def apply_theme(self, colors):
        # The currency list's popup ignores the window stylesheet on some platforms, so style it directly.
        self.currency_input.view().setStyleSheet(
            f"background: {colors['surface']}; color: {colors['text']}; selection-background-color: {ACCENT}; selection-color: white;"
        )

    def load_settings(self):
        config = load_config()
        self.business_name_input.setText(config["business_name"])
        currency = config["currency"]
        if self.currency_input.findText(currency) == -1:
            self.currency_input.addItem(currency)
        self.currency_input.setCurrentText(currency)

    def save_settings(self):
        business_name = self.business_name_input.text().strip()
        if not business_name:
            self.status.setText("Business name is required.")
            return

        config = load_config()
        config["business_name"] = business_name
        config["currency"] = self.currency_input.currentText()

        try:
            save_config(config)
        except Exception as error:
            self.status.setText(friendly_error(error, "save your settings"))
            return

        self.status.setText("Business settings saved successfully.")
        self.settings_saved.emit()
