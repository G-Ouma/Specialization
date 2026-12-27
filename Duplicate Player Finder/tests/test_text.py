import pytest

from app.text import search_key


@pytest.mark.parametrize("typed, key", [
    ("Brian OTIENO", "brian otieno"),
    ("  Brian   Otieno ", "brian otieno"),
    ("José Núñez", "jose nunez"),
    ("Ng'ang'a", "nganga"),
    ("Ng’ang’a", "nganga"),
    ("Abdul-Aziz", "abdul aziz"),
])
def test_search_key(typed, key):
    assert search_key(typed) == key


def test_no_name():
    assert search_key(None) is None
