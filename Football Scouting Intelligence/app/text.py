"""Text helpers shared by the models and queries."""

import unicodedata

# Letters that Unicode does not split into a base letter plus an accent
SPECIAL_LETTERS = str.maketrans({"ø": "o", "æ": "ae", "œ": "oe", "ß": "ss", "ł": "l", "đ": "d", "ı": "i", "þ": "th"})


def search_key(text):
    """Lower case without accents, so 'ozil' finds 'Mesut Özil' and 'di maria' finds 'Ángel Di María'."""
    if text is None:
        return None
    decomposed = unicodedata.normalize("NFKD", text.lower().translate(SPECIAL_LETTERS))
    stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(stripped.translate(SPECIAL_LETTERS).replace("-", " ").split())
