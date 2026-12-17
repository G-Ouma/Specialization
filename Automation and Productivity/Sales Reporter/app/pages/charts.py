"""The two Dashboard charts: revenue over time and the top items by revenue."""

import math

from PySide6.QtCharts import QBarCategoryAxis, QBarSeries, QBarSet, QCategoryAxis, QChart, QChartView, QHorizontalBarSeries
from PySide6.QtCore import QMargins, Qt
from PySide6.QtGui import QColor, QCursor, QFont, QPainter, QPen
from PySide6.QtWidgets import QFrame, QLabel, QToolTip, QVBoxLayout

from app.theme import ACCENT, palette

MAX_BAR_LABELS = 8


def nice_step(largest, steps=4):
    """A round step (1, 2 or 5 times a power of ten) that splits 0..largest into about `steps` parts."""
    if largest <= 0:
        return 1
    rough = largest / steps
    magnitude = 10 ** math.floor(math.log10(rough))
    for multiple in (1, 2, 5, 10):
        if multiple * magnitude >= rough:
            return multiple * magnitude
    return 10 * magnitude


def money_axis(largest):
    """A value axis whose labels have thousands commas (QValueAxis can't show them)."""
    step = nice_step(largest)
    top = step * max(1, math.ceil(largest / step))
    axis = QCategoryAxis()
    axis.setLabelsPosition(QCategoryAxis.AxisLabelsPosition.AxisLabelsPositionOnValue)
    axis.setRange(0, top)
    axis.setStartValue(0)
    value = 0
    while value <= top:
        axis.append(f"{value:,.0f}", value)
        value += step
    return axis


class ChartCard(QFrame):
    """A card with a title, a bar chart, and a message shown instead of the chart when there's no data."""

    horizontal = False

    def __init__(self, title, empty_message, parent=None):
        super().__init__(parent)
        self.setObjectName("metricCard")
        self.currency = ""
        self.empty_message = empty_message
        self.colors = palette("Light")
        self.labels = []
        self.values = []

        layout = QVBoxLayout(self)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("metricTitle")
        layout.addWidget(self.title_label)

        self.chart = QChart()
        self.chart.legend().hide()
        self.chart.setMargins(QMargins(0, 0, 16, 0))
        self.chart.setBackgroundRoundness(0)
        self.view = QChartView(self.chart)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setMinimumHeight(240)
        layout.addWidget(self.view)

        self.empty_label = QLabel(empty_message)
        self.empty_label.setObjectName("metricTitle")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setWordWrap(True)
        self.empty_label.setMinimumHeight(240)
        layout.addWidget(self.empty_label)

        self.show_data([], [])

    def show_data(self, labels, values, currency=None, empty_message=None):
        self.labels, self.values = list(labels), [float(value) for value in values]
        if currency is not None:
            self.currency = currency
        has_data = any(value > 0 for value in self.values)
        self.empty_label.setText(empty_message or self.empty_message)
        self.view.setVisible(has_data)
        self.empty_label.setVisible(not has_data)
        self.redraw()

    def apply_theme(self, colors):
        self.colors = colors
        self.redraw()

    def redraw(self):
        self.chart.removeAllSeries()
        for axis in self.chart.axes():
            self.chart.removeAxis(axis)

        surface = QColor(self.colors["surface"])
        self.chart.setBackgroundBrush(surface)
        self.chart.setPlotAreaBackgroundVisible(False)
        self.view.setBackgroundBrush(surface)

        if not self.labels:
            return

        bars = QBarSet("Revenue")
        bars.append(self.values)
        bars.setColor(QColor(ACCENT))
        bars.setBorderColor(QColor(ACCENT))
        bars.hovered.connect(self.show_tooltip)

        series = QHorizontalBarSeries() if self.horizontal else QBarSeries()
        series.setBarWidth(0.6)
        series.append(bars)
        self.chart.addSeries(series)

        category_axis = self.category_axis()
        value_axis = money_axis(max(self.values))

        text, muted, border = QColor(self.colors["text"]), QColor(self.colors["muted"]), QColor(self.colors["border"])
        label_font = QFont()
        label_font.setPointSize(9)
        for axis in (category_axis, value_axis):
            axis.setLabelsColor(muted)
            axis.setLabelsFont(label_font)
            axis.setLinePen(QPen(border))
        category_axis.setGridLineVisible(False)
        value_axis.setGridLinePen(QPen(border, 1, Qt.PenStyle.DotLine))
        category_axis.setLabelsColor(text)

        if self.horizontal:
            self.chart.addAxis(category_axis, Qt.AlignmentFlag.AlignLeft)
            self.chart.addAxis(value_axis, Qt.AlignmentFlag.AlignBottom)
        else:
            self.chart.addAxis(category_axis, Qt.AlignmentFlag.AlignBottom)
            self.chart.addAxis(value_axis, Qt.AlignmentFlag.AlignLeft)
        series.attachAxis(category_axis)
        series.attachAxis(value_axis)

    def category_axis(self):
        """One label per bar, or for long runs of bars every few bars so the labels don't get cut off."""
        if self.horizontal or len(self.labels) <= MAX_BAR_LABELS:
            axis = QBarCategoryAxis()
            axis.append(self.labels)
            return axis

        every = math.ceil(len(self.labels) / MAX_BAR_LABELS)
        axis = QCategoryAxis()
        axis.setLabelsPosition(QCategoryAxis.AxisLabelsPosition.AxisLabelsPositionOnValue)
        axis.setRange(-0.5, len(self.labels) - 0.5)
        for index in range(0, len(self.labels), every):
            axis.append(self.labels[index], index)
        return axis

    def show_tooltip(self, status, index):
        if status and 0 <= index < len(self.values):
            amount = f"{self.values[index]:,.2f}"
            QToolTip.showText(QCursor.pos(), f"{self.labels[index]}: {self.currency} {amount}" if self.currency else f"{self.labels[index]}: {amount}")
        else:
            QToolTip.hideText()


class RevenueTrendChart(ChartCard):
    def __init__(self, parent=None):
        super().__init__("Revenue by Day", "No sales in this period.", parent)


class TopItemsChart(ChartCard):
    horizontal = True

    def __init__(self, parent=None):
        super().__init__("Top 5 Items by Revenue", "No sales in this period.", parent)

    def show_data(self, labels, values, currency=None, empty_message=None):
        # Horizontal bars draw the first category at the bottom; reverse so the best seller is on top.
        super().show_data(list(labels)[::-1], list(values)[::-1], currency, empty_message)

    def items(self):
        """Item names, best seller first."""
        return self.labels[::-1]
