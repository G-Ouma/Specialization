import pytest

from app.text import SPELLING_GROUPS, match_key, search_key


@pytest.mark.parametrize("typed, key", [
    ("Brian OTIENO", "brian otieno"),
    ("  Brian   Otieno ", "brian otieno"),
    ("José Núñez", "jose nunez"),
    ("Ng'ang'a", "nganga"),
    ("Ng’ang’a", "nganga"),
    ("Abdul-Aziz", "abdul aziz"),
    ("J.K. Ouma", "j k ouma"),
])
def test_search_key(typed, key):
    assert search_key(typed) == key


def test_no_name():
    assert search_key(None) is None


def test_match_key_uses_the_usual_spelling():
    assert match_key("Muhammad Aly") == match_key("Mohamed Ali") == "mohamed ali"


def test_no_spelling_is_in_two_groups():
    names = [name for group in SPELLING_GROUPS for name in group]
    assert len(names) == len(set(names))
