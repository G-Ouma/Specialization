"""Checks the brief against its sources in plain Python, so the AI doesn't mark its own work.

For every sentence: does it cite a source, does that source exist, and do its figures and
quotations really appear in the text we retrieved?
"""
import re
from datetime import date

CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
LOOSE_CITATION = re.compile(r"\[\s*((?:(?:sources?|refs?\.?)\s*)?#?\d+(?:\s*(?:,|;|&|and|-|–)\s*(?:sources?\s*)?#?\d+)*)\s*\]", re.I)
ABBREVIATION = re.compile(
    r"(?:\b(?:Dr|Mr|Mrs|Ms|Prof|St|No|vs|etc|e\.g|i\.e|al|approx|est|Inc|Ltd|Co|Fig|Kshs?|Sh|Shs|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)|\b[A-Z])\.$"
)

SCALES = {"thousand": 1e3, "k": 1e3, "million": 1e6, "mn": 1e6, "m": 1e6, "billion": 1e9, "bn": 1e9, "b": 1e9, "trillion": 1e12, "tn": 1e12}
NUMBER = re.compile(
    r"(?<![\w.])(?<![A-Za-z][-‑–])"
    r"(\d{1,3}(?:[,\u00a0\u202f]\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?:[\s\u00a0-]?(thousand|million|billion|trillion|bn|mn|tn)\b|([kmb])\b)?"
    r"(\s?(?:%|per\s?cent|percent))?",
    re.I,
)
CURRENCY = r"(?:[$€£]|\b(?:[A-Z]{3}|Kshs?|Sh))\.?\s*"
WORDS = {word: number for number, word in enumerate(
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split(), start=1)}
WORDS.update({"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
              "half": 50, "quarter": 25, "hundred": 100})
WORD_NUMBER = re.compile(rf"\b({'|'.join(WORDS)})\b(?:[\s-](thousand|million|billion|trillion)\b)?", re.I)
HEDGE = re.compile(rf"\b(?:about|around|nearly|almost|roughly|approximately|over|more than|under|less than|some|close to)\s+(?:{CURRENCY})?$", re.I)
QUOTE = re.compile(r"[“\"]([^”\"]+)[”\"]")

# A forecast or estimate is somebody's opinion of the future, so the sentence has to say whose
FORECAST = re.compile(r"\b(projected|forecast(?:ed)?|predicted|estimated|(?:is|are) expected to|will (?:reach|exceed|grow))\b", re.I)
SAYS_WHO = re.compile(r"\b([Aa]ccording to|says?|said|estimates|projects|forecasts|predicts|expects|reports|puts|by [A-Z]\w+)\b")

MONTHS = "January February March April May June July August September October November December".split()
DATE = rf"(?:(?P<day>\d{{1,2}})\s+)?(?P<month>{'|'.join(MONTHS)})(?:\s+(?P<day_after>\d{{1,2}}),?)?\s+(?P<year>20\d\d)"
DEADLINE = re.compile(rf"\b(?:before|by|until|past|ahead of|prior to|no later than|upcoming)\s+(?:the\s+)?(?:end of\s+)?(?P<date>{DATE})")
STILL_TO_COME = re.compile(r"\b(?:will|upcoming|arrives?|approach(?:es|ing)|looms?|looming|(?:is|are) (?:set|due|scheduled) to)\b", re.I)

# A sentence about the evidence itself has nothing to cite
ABOUT_EVIDENCE = re.compile(r"\b((?:the|these|our|other) sources|no sources?|evidence|this brief|not (?:stated|reported|available))\b", re.I)


# ---------- Sentences and citations ----------

def tidy_citations(text: str) -> str:
    """Write every citation the same way: '[Source 1; Source 3]' and '[1][3]' become '[1, 3]'."""
    def rewrite(match):
        numbers = []
        for part in re.split(r"\s*(?:,|;|&|and)\s*", match.group(1), flags=re.I):
            digits = [int(value) for value in re.findall(r"\d+", part)]
            if len(digits) == 2 and 0 < digits[1] - digits[0] < 20:
                digits = list(range(digits[0], digits[1] + 1))
            numbers += digits
        return f"[{', '.join(str(number) for number in dict.fromkeys(numbers))}]"

    text = LOOSE_CITATION.sub(rewrite, text)
    return re.sub(r"\](?:\s*)\[(?=\d)", ", ", text)


def split_sentences(text: str) -> list[str]:
    """Sentences exactly as they appear in the text, so each one can be found and replaced."""
    sentences = []
    for paragraph in text.split("\n"):
        start = 0
        for gap in re.finditer(r"(?<=[.!?”\"\])])\s+(?=[A-Z0-9“\"(])", paragraph):
            before = paragraph[start:gap.start()]
            # A citation can sit before or after the full stop; either way it ends the sentence
            if ABBREVIATION.search(before) or not re.search(r"[.!?][”\"]?(?:\s*\[[\d, ]+\])?$", before):
                continue
            sentences.append(before.strip())
            start = gap.end()
        if paragraph[start:].strip():
            sentences.append(paragraph[start:].strip())
    return sentences


def cited_ids(text: str) -> list[int]:
    return list(dict.fromkeys(int(number) for match in CITATION.finditer(text) for number in match.group(1).split(",")))


# ---------- Figures and quotations ----------

def numbers(text: str):
    """Each number in the text: the match, its value as written, and its scale ('1.2 million' is 1.2 and 1,000,000)."""
    text = re.sub(r"\b(KES|Kshs?|Sh|USD|US|EUR|GBP|UGX|TZS)\.?(?=\d)", r"\1 ", text)  # 'Sh9.4' as 'Sh 9.4'
    for match in NUMBER.finditer(text):
        scale = SCALES.get((match.group(2) or match.group(3) or "").lower(), 1)
        yield match, float(re.sub(r"[,\u00a0\u202f]", "", match.group(1))), scale


def source_values(text: str) -> set[float]:
    values = set()
    for _, value, scale in numbers(text):
        values.update((round(value, 6), round(value * scale, 6)))
    for match in WORD_NUMBER.finditer(text):
        value = WORDS[match.group(1).lower()]
        values.update((value, value * SCALES.get((match.group(2) or "").lower(), 1)))
    return values


def missing_figures(sentence: str, text: str) -> list[str]:
    """Figures in the sentence that the text doesn't contain."""
    values = source_values(text)
    missing = []
    for match, value, scale in numbers(CITATION.sub("", sentence)):
        value *= scale
        before = match.string[max(0, match.start() - 30):match.start()]
        has_unit = scale > 1 or match.group(4)
        currency = re.search(f"{CURRENCY}$", before)
        if value <= 10 and value == int(value) and not has_unit and not currency:
            continue  # "3 main reasons" is counting, not a claimed statistic
        if round(value, 6) in values:
            continue
        year = 1900 <= value <= 2100 and not has_unit and not currency
        if not year and HEDGE.search(before) and any(abs(value - known) <= 0.02 * known for known in values if known > 0):
            continue  # "about 45%" for 45.2%
        missing.append(named_number(match, before) or match.group(0).strip())
    return missing


def named_number(match, before: str) -> str:
    """'Windows 11' when the number belongs to a name, so the reader sees what is really missing."""
    name = re.search(r"\S\s+([A-Z][A-Za-z]+)\s$", before)
    if not name or name.group(1) in MONTHS or not match.group(0).strip().isdigit():
        return ""
    return f"{name.group(1)} {match.group(0).strip()}"


def plain(text: str) -> str:
    """Lower case words only, so punctuation and spacing don't stop a match."""
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())


def unnamed_forecast(sentence: str) -> bool:
    """A forecast with a statistic in it that doesn't say who made it."""
    if not FORECAST.search(sentence) or SAYS_WHO.search(sentence):
        return False
    return any(scale > 1 or match.group(4) for match, _, scale in numbers(CITATION.sub("", sentence)))


def passed_date(text: str, today: date, heading: bool = False) -> str:
    """A date the text treats as still ahead although it's behind us, or blank.

    Advice is caught by its deadline ("before April 2026"), a heading by its wording ("arrives in April 2026").
    """
    if heading:
        found = re.finditer(f"(?P<date>{DATE})", text) if STILL_TO_COME.search(text) else []
    else:
        found = DEADLINE.finditer(text)
    for match in found:
        year, month, day = int(match["year"]), MONTHS.index(match["month"]) + 1, int(match["day"] or match["day_after"] or 0)
        now = (today.year, today.month, today.day) if day else (today.year, today.month)
        if ((year, month, day) if day else (year, month)) < now:
            return match["date"]
    return ""


def missing_quotes(sentence: str, text: str) -> list[str]:
    known = plain(text)
    return [quote for quote in QUOTE.findall(sentence) if len(quote.split()) >= 4 and plain(quote) not in known]


# ---------- The whole check ----------

def check_text(text: str, sources: list[dict], needs_source: bool, topic: str = "") -> list[dict]:
    """The problems found, one per sentence at most: {'sentence', 'problem'}."""
    by_id = {source["id"]: f"{source['title']}\n{source['published']}\n{source['text']}" for source in sources}
    everything = "\n".join(by_id.values())
    problems = []

    for sentence in split_sentences(text):
        cited = cited_ids(sentence)
        unknown = [number for number in cited if number not in by_id]
        known = [number for number in cited if number in by_id]
        problem = ""

        if unknown:
            problem = f"Cites source {unknown[0]}, which doesn't exist."
        elif needs_source and not cited and not ABOUT_EVIDENCE.search(sentence):
            problem = "No source is given for this."
        else:
            text_to_check = "\n".join(by_id[number] for number in known) if known else everything
            where = "the cited source" if len(known) == 1 else "the cited sources" if known else "any source"
            figures_missing = missing_figures(sentence, f"{topic}\n{text_to_check}")
            quotes_missing = missing_quotes(sentence, text_to_check)
            if figures_missing:
                figure = figures_missing[0]
                problem = f"{'The figure ' if figure[0].isdigit() else ''}{figure} isn't in {where}."
            elif known and unnamed_forecast(sentence):
                problem = "Doesn't say who made this forecast or estimate."
            elif quotes_missing:
                problem = f"The quotation isn't in {where}, word for word."

        if problem:
            problems.append({"sentence": sentence, "problem": problem})
    return problems
