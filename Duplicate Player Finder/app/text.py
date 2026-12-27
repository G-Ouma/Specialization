"""Text helpers for comparing names."""

import unicodedata

# Letters that Unicode does not split into a base letter plus an accent
SPECIAL_LETTERS = str.maketrans({"ø": "o", "æ": "ae", "œ": "oe", "ß": "ss", "ł": "l", "đ": "d", "ı": "i", "þ": "th"})

# Apostrophes are often typed differently or left out, as in Ng'ang'a and Nganga
APOSTROPHES = str.maketrans("", "", "'’‘ʼ`´")


def search_key(text):
    """Lower case without accents, apostrophes, hyphens or full stops, so "Ng'ang'a" and "Nganga" are the same."""
    if text is None:
        return None
    lowered = text.lower().translate(APOSTROPHES).translate(SPECIAL_LETTERS)
    decomposed = unicodedata.normalize("NFKD", lowered)
    stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(stripped.replace("-", " ").replace(".", " ").split())


# Names that are often typed in more than one way. The first of each group stands for all of them.
SPELLING_GROUPS = [
    ("abdallah", "abdalla", "abdullah", "abdulla"), ("ali", "aly"), ("allan", "alan", "allen"), ("brian", "bryan"), ("dennis", "denis"),
    ("eric", "erick", "erik"), ("geoffrey", "jeffrey", "jeffery", "jeff"), ("hassan", "hasan"), ("hussein", "hussain", "husein", "husain"),
    ("ian", "iain"), ("ibrahim", "ebrahim"), ("isaac", "isaack", "isack", "isaak"), ("ismail", "ismael"), ("jackson", "jakson"),
    ("mohamed", "mohammed", "mohammad", "mohamad", "muhammad", "muhammed", "muhamed", "muhamad"), ("nicholas", "nicolas", "nickolas"),
    ("omar", "umar"), ("philip", "phillip", "philips"), ("samuel", "samwel"), ("stephen", "steven", "stephan"), ("victor", "viktor"),
    ("yusuf", "yussuf", "yusuph", "yousuf", "youssef"),
]
USUAL_SPELLING = {name: group[0] for group in SPELLING_GROUPS for name in group}


def match_key(text):
    """The search key with each name in its usual spelling, so "Muhammad Ali" and "Mohamed Aly" are the same.

    It is stored in players.match_name. After a change to SPELLING_GROUPS, stored names need a migration
    that works them out again.
    """
    return " ".join(USUAL_SPELLING.get(word, word) for word in search_key(text).split())
