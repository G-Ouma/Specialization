"""Checks that what an AI wrote is backed by the facts it was given.

The written verdict uses numbers_in() for every model. invented_facts() is for the chat on
our own model: small open models sometimes answer from memory, naming players we don't hold
or giving an age or preferred foot our data doesn't have.
"""

import re

from app.text import search_key

UNITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen",
         "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
SPELLED = {word: value for value, word in enumerate(UNITS)} | TENS | {
    f"{ten}{joiner}{UNITS[unit]}": value + unit for ten, value in TENS.items() for unit in range(1, 10) for joiner in "- "
}
# Only a spelled number in front of a stat counts, so "one of the best" is fine
SPELLED_STAT = re.compile(
    rf"\b({'|'.join(sorted(SPELLED, key=len, reverse=True))})\s+(?:percent|per cent|%|goals?|assists?|games?|minutes?|shots?|starts?|saves?)\b",
    re.IGNORECASE,
)


def numbers_in(text):
    """Every number in the text as digits, including spelled-out stats such as "six percent"."""
    spelled = {str(SPELLED[match.lower()]) for match in SPELLED_STAT.findall(text)}
    return spelled | {number.rstrip(".,").replace(",", "") for number in re.findall(r"\d[\d.,]*", text)}


# Two or more capitalised words in a row, such as "Kylian Mbappé" or "Virgil van Dijk"
NAME = re.compile(r"[^\W\d_a-z][\w'’-]+(?: (?:de|da|di|do|dos|del|van|der|den|von|el|al|bin|ben|le|la|N'))*(?: [^\W\d_a-z][\w'’-]+)+")
AGE = re.compile(r"\b(?:aged?|age of)\W+\d{2}\b|\b\d{2}[ -]years?[ -]old\b", re.IGNORECASE)
FOOT = re.compile(r"\b(?:left|right)\W?foot(?:ed|er)?\b", re.IGNORECASE)
SAYS_NO = re.compile(r"\b(?:no|not|cannot|without)\b|n['’]t\b", re.IGNORECASE)
SMALL_NUMBER = 10  # "the top three", "2 options": counting, not a statistic


def words_in(text):
    return set(re.findall(r"\w+", search_key(text)))


def invented_facts(text, sources, question=""):
    """Names, numbers, ages and preferred feet in the text that appear nowhere in the sources, as short descriptions."""
    known_words = words_in(sources)
    names = [name for name in dict.fromkeys(NAME.findall(text)) if is_unknown(name, known_words)]

    known = [float(number) for number in numbers_in(sources) if is_number(number)]
    numbers = [
        number for number in sorted(numbers_in(text))
        if is_number(number) and float(number) > SMALL_NUMBER and not any(rounds_to(value, number) for value in known)
    ]
    ages = [age for age in AGE.findall(text) if not numbers_in(age) <= numbers_in(question)]
    # "Our data doesn't have preferred foot" is honest; "left-footed full-backs:" is a claim
    feet = [] if SAYS_NO.search(text) else list(dict.fromkeys(FOOT.findall(text)))
    return names + numbers + ages + feet


# What scouts ask about that our data doesn't hold
NOT_HELD = {
    "ages": re.compile(r"\byoung(?:er|est|ster)?\b|\b[Uu]nder[ -]?(?:1[6-9]|2\d)\b(?! games| minutes)|\bU-?(?:1[6-9]|2[0-3])\b|\byears? old\b"),
    "prices or wages": re.compile(r"\bcheap(?:er|est)?\b|\bprices?\b|\bwages?\b|\bsalary\b|\bbudget\b", re.IGNORECASE),
    "preferred feet": FOOT,
}


def missing_data_note(question, reply):
    """A first line saying what we couldn't check, when the scout asked for it and the reply doesn't say so."""
    missing = [label for label, pattern in NOT_HELD.items() if pattern.search(question)]
    if not missing or SAYS_NO.search(reply):
        return ""
    return f"Our data doesn't have {' or '.join(missing)}, so I couldn't check that part.\n\n"


def is_unknown(name, known_words):
    """The surname, or any two words, can't be found. One other new word is just how a sentence starts: "Try Harry Kane"."""
    words = search_key(re.sub(r"['’]s?$", "", name)).split()
    unknown = [not words_in(word) <= known_words for word in words]
    return unknown[-1] or sum(unknown) > 1


def is_number(text):
    return re.fullmatch(r"\d+(\.\d+)?", text) is not None


def rounds_to(value, number):
    decimals = len(number.partition(".")[2])
    return abs(value - float(number)) <= 0.5 * 10 ** -decimals + 1e-9
