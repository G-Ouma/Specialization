import re

import pytest
from PySide6.QtWidgets import QApplication, QLabel

from app import theme
from app.theme import PALETTES, build_stylesheet, set_tone


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.mark.parametrize("name", PALETTES)
def test_every_placeholder_is_filled(name):
    stylesheet = build_stylesheet(name)

    assert not re.search(r"@[a-z_]+", stylesheet)
    assert PALETTES[name]["surface"] in stylesheet
    assert f"chevron-down-{name.lower()}.svg" in stylesheet


def test_both_themes_define_the_same_colours():
    assert PALETTES["Light"].keys() == PALETTES["Dark"].keys()


def test_icons_in_the_stylesheet_exist():
    for path in re.findall(r"url\(([^)]+)\)", build_stylesheet("Light") + build_stylesheet("Dark")):
        assert theme.Path(path).is_file(), path


def test_unknown_placeholder_is_reported(tmp_path, monkeypatch):
    qss = tmp_path / "theme.qss"
    qss.write_text("QLabel { color: @nonsense; }", encoding="utf-8")
    monkeypatch.setattr(theme, "STYLESHEET_PATH", qss)

    with pytest.raises(KeyError, match="@nonsense"):
        build_stylesheet("Light")


def test_set_tone_colours_a_label_through_the_stylesheet(app):
    app.setStyleSheet(build_stylesheet("Light"))
    label = QLabel("Report not sent.")

    set_tone(label, "error")
    assert label.property("tone") == "error"
    assert label.palette().color(label.foregroundRole()).name() == PALETTES["Light"]["danger"].lower()

    set_tone(label)
    assert label.palette().color(label.foregroundRole()).name() == PALETTES["Light"]["text"].lower()
