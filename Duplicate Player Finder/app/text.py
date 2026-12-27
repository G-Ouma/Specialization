"""Text helpers for comparing names."""

import unicodedata

# Letters that Unicode does not split into a base letter plus an accent
SPECIAL_LETTERS = str.maketrans({"ø": "o", "æ": "ae", "œ": "oe", "ß": "ss", "ł": "l", "đ": "d", "ı": "i", "þ": "th"})

# Apostrophes are often typed differently or left out, as in Ng'ang'a and Nganga
APOSTROPHES = str.maketrans("", "", "'’‘ʼ`´")


def search_key(text):
    """Lower case without accents, apostrophes or hyphens, so "Ng'ang'a" and "Nganga" are the same."""
    if text is None:
        return None
    lowered = text.lower().translate(APOSTROPHES).translate(SPECIAL_LETTERS)
    decomposed = unicodedata.normalize("NFKD", lowered)
    stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(stripped.replace("-", " ").split())
