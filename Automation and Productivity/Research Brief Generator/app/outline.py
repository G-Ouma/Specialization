"""The order and wording of a finished brief, shared by the PDF, Word and Markdown versions."""
import re
from datetime import date

DRAFT_NOTE = "An AI wrote this draft from the sources listed. Read the sources behind any point you plan to act on."


def long_date(value: str) -> str:
    """'2026-03-04' as '4 March 2026'. Anything else is returned as it is."""
    try:
        day = date.fromisoformat(value)
    except ValueError:
        return value
    return f"{day.day} {day:%B %Y}"


def paragraphs(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]


def support(finding: dict) -> str:
    """How many separate websites a finding cites. Counted by code, not judged by the AI."""
    sites = finding["sites"]
    if sites == 0:
        return "No source cited"
    return "Draws on 1 website only" if sites == 1 else f"Draws on {sites} websites"


def check_summary(checks: dict) -> str:
    left = len(checks["left"])
    text = f"{checks['claims']} cited sentences were checked against their sources"
    text += f", and {checks['corrected']} corrected or removed." if checks["corrected"] else "."
    if left:
        text += f" {left} {'sentence' if left == 1 else 'sentences'} still {'needs' if left == 1 else 'need'} your own check."
    left_out = checks.get("left_out", [])  # briefs saved by older versions don't have it
    if left_out:
        sites = ", ".join(dict.fromkeys(page["site"] for page in left_out))
        text += f" Left out as unreliable: {sites}."
    if not checks["reviewed"]:
        text += " Only figures, quotations and source numbers were checked, because the AI review of meaning didn't run."
    return text


def sections(brief: dict) -> list[tuple[str, list[tuple]]]:
    """Each section's heading and its blocks: ('text', t), ('finding', heading, t, support), ('point', t),
    ('action', action, reason) or ('flag', section, sentence, problem)."""
    found = [
        ("Summary", [("text", part) for part in paragraphs(brief["summary"])]),
        ("Background", [("text", part) for part in paragraphs(brief["background"])]),
        ("Findings", [("finding", item["heading"], item["text"], support(item)) for item in brief["findings"]]),
        ("Where the sources disagree", [("point", item) for item in brief["disagreements"]]),
        ("What this means", [("text", part) for part in paragraphs(brief["implications"])]),
        ("Recommendations", [("action", item["action"], item["reason"]) for item in brief["recommendations"]]),
        ("What the sources don't answer", [("point", item) for item in brief["gaps"]]),
        ("Check these yourself", [("flag", item["section"], item["sentence"], item["problem"]) for item in brief["checks"]["left"]]),
    ]
    return [(heading, blocks) for heading, blocks in found if blocks]


def source_groups(brief: dict) -> list[tuple[str, list[dict]]]:
    cited = [source for source in brief["sources"] if source["cited"]]
    other = [source for source in brief["sources"] if not source["cited"]]
    return [(heading, group) for heading, group in (("Sources", cited), ("Also found, not cited", other)) if group]


def source_details(source: dict, retrieved: str) -> str:
    """'worldbank.org · International body · Published 4 March 2026 · Read 23 December 2026'"""
    details = [source["site"], source["kind"]]
    details.append(f"Published {long_date(source['published'])}" if source["published"] else "No date found")
    details.append(f"Read {long_date(retrieved)}")
    if source.get("doubt"):
        details.append(f"Weak source: {source['doubt']}")
    return " · ".join(detail for detail in details if detail)


def file_name(brief: dict, extension: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", brief["topic"].lower()).strip("-")[:60].rstrip("-")
    return f"{slug or 'research-brief'}-{brief['date']}.{extension}"
