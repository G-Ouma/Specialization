import pytest
from PySide6.QtWidgets import QApplication

from app.pages.charts import RevenueTrendChart, TopItemsChart, money_axis, nice_step
from app.theme import palette


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.mark.parametrize("largest,expected", [(0, 1), (900, 500), (2160, 1000), (5045, 2000), (48000, 20000)])
def test_nice_step(largest, expected):
    assert nice_step(largest) == expected


def test_money_axis_labels_have_thousands_commas(app):
    axis = money_axis(5045)

    assert axis.categoriesLabels() == ["0", "2,000", "4,000", "6,000"]
    assert axis.max() == 6000


def test_top_items_chart_puts_best_seller_on_top(app):
    chart = TopItemsChart()
    chart.show_data(["Unga", "Milk", "Bread"], [2160, 490, 455], "KES")

    assert chart.items() == ["Unga", "Milk", "Bread"]
    # Qt draws the first horizontal bar at the bottom, so the chart holds them in reverse.
    assert chart.labels == ["Bread", "Milk", "Unga"]
    assert not chart.view.isHidden()
    assert chart.empty_label.isHidden()


def test_chart_shows_message_when_there_are_no_sales(app):
    chart = RevenueTrendChart()
    chart.show_data(["01 Dec", "02 Dec"], [0, 0], "KES")

    assert chart.view.isHidden()
    assert not chart.empty_label.isHidden()
    assert chart.empty_label.text() == "No sales in this period."


def test_long_runs_of_bars_label_every_few_bars(app):
    chart = RevenueTrendChart()
    labels = [f"{day:02d} Dec" for day in range(1, 31)]
    chart.show_data(labels, [100] * 30, "KES")

    x_axis = next(axis for axis in chart.chart.axes() if axis.orientation().name == "Horizontal")
    assert x_axis.categoriesLabels() == ["01 Dec", "05 Dec", "09 Dec", "13 Dec", "17 Dec", "21 Dec", "25 Dec", "29 Dec"]


def test_chart_follows_theme(app):
    chart = TopItemsChart()
    chart.show_data(["Unga"], [100], "KES")

    chart.apply_theme(palette("Dark"))

    assert chart.chart.backgroundBrush().color().name() == palette("Dark")["surface"].lower()
