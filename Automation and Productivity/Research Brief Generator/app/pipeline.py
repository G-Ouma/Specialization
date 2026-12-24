"""The whole job, from a topic to a finished brief."""
import re
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Callable

from app import research, writer
from app.checks import CITATION, cited_ids, split_sentences
from app.config import DEPTHS, BriefError, require_keys

Progress = Callable[[str, str], None]

STEPS = {"plan": "Plan the searches", "search": "Search the web", "write": "Write the brief", "check": "Check it against the sources"}
PERIODS = ("any", "month", "year")


@dataclass(frozen=True)
class Options:
    depth: str = "standard"
    notes: str = ""            # who the brief is for and what they need from it
    period: str = "any"
    sites: list[str] = field(default_factory=list)  # search only these websites
    refresh: bool = False      # search again instead of using saved results


def clean_sites(values: list[str]) -> list[str]:
    """'https://www.knbs.or.ke/reports' as 'knbs.or.ke'."""
    sites = []
    for value in values:
        site = re.sub(r"^https?://", "", value.strip().lower()).split("/")[0].removeprefix("www.")
        if not site:
            continue
        if not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", site):
            raise ValueError(f"{value.strip()} doesn't look like a website. Write it like knbs.or.ke.")
        sites.append(site)
    return list(dict.fromkeys(sites))


def create_brief(topic: str, options: Options = Options(), progress: Progress = lambda step, detail: None) -> dict:
    topic = " ".join(topic.split())
    if not topic:
        raise BriefError("Enter a topic to research.")
    require_keys()
    depth, today = DEPTHS[options.depth], date.today()
    candidates = depth.sources * 2  # more than needed, so the weaker half can be dropped
    today_text = f"{today.day} {today:%B %Y}"

    progress("plan", "Breaking the topic into questions")
    searches = research.plan_searches(topic, options.notes, depth.searches, today_text)

    progress("search", f"Running {count(len(searches), 'search', 'searches')}")
    rounds = research.run_searches(searches, options.period, options.sites, options.refresh)
    sources = research.pick_sources(rounds, candidates, options.sites)

    if depth.extra_searches and sources:
        progress("search", "Looking for what the first searches missed")
        extra = research.plan_extra_searches(topic, options.notes, searches, sources, depth.extra_searches, today_text)
        if extra:
            searches += extra
            rounds += research.run_searches(extra, options.period, options.sites, options.refresh)
            sources = research.pick_sources(rounds, candidates, options.sites)

    if not sources:
        raise BriefError(nothing_found(options))

    progress("search", "Checking for newer news on what the sources say")
    updates = research.plan_update_searches(topic, sources, depth.update_searches, today_text)
    if updates:
        try:
            newer = research.run_searches(updates, "year" if options.period == "any" else options.period, options.sites, options.refresh)
        except BriefError:
            newer = []  # an extra, so the brief goes ahead with what it has
        if newer:
            searches += updates
            rounds = newer + rounds  # first in line, so the newest page isn't the one that gets cut
            sources = research.pick_sources(rounds, candidates, options.sites)

    left_out = []
    if not options.sites:  # sites the user named are trusted
        progress("search", f"Judging {count(len(sources), 'page')} for reliability")
        sources, left_out = research.vet_sources(sources, topic, depth.sources)
    sources = sources[:depth.sources]

    progress("write", f"Reading {count(len(sources), 'source')} from {count(len({item['site'] for item in sources}), 'website')}")
    draft = writer.write_draft(topic, options.notes, options.depth, sources, today_text)

    progress("check", "Comparing every claim with its source")
    checks = check_and_correct(draft, sources, topic, today, progress)
    if not draft["findings"]:
        raise BriefError("The sources didn't support any findings on this topic. Try a broader topic or a deeper search.")

    checks["left_out"] = [{"site": source["site"], "title": source["title"], "url": source["url"], "reason": source["doubt"]} for source in left_out]
    order_sources(draft, sources, checks["left"])
    for finding in draft["findings"]:
        used = {source["site"]: source.get("sells", False) for source in sources if source["id"] in cited_ids(finding["text"])}
        finding["sites"], finding["sellers"] = len(used), sum(used.values())

    return {
        "topic": topic, "date": today.isoformat(), "options": asdict(options), **draft,
        "questions_researched": [search.question for search in searches], "sources": sources, "checks": checks,
    }


def check_and_correct(draft: dict, sources: list[dict], topic: str, today: date, progress: Progress) -> dict:
    """Check, correct once, and check again. Whatever still fails stays visible to the reader."""
    today_text = f"{today.day} {today:%B %Y}"
    problems = writer.find_problems(draft, sources, topic, today)
    reviewed = True
    try:
        problems += writer.review_claims(draft, sources, {problem["sentence"] for problem in problems}, today_text)
    except BriefError:
        reviewed = False  # the brief is written and the plain checks ran, so don't lose it

    corrected, left = 0, problems
    if problems:
        progress("check", f"Correcting {count(len(problems), 'sentence')}")
        try:
            corrected = writer.correct(draft, problems, sources, topic, today_text)
            left = writer.find_problems(draft, sources, topic, today)
            # A sentence the reviewer doubted and the editor left alone is still in doubt
            seen = {problem["sentence"] for problem in left}
            for problem in problems:
                still_there = any(problem["sentence"] in writer.read(draft, item["path"]) for item in writer.passages(draft))
                if still_there and problem["sentence"] not in seen:
                    left.append(problem)
        except BriefError:
            pass

    claims = sum(
        1 for passage in writer.passages(draft)
        for sentence in split_sentences(writer.read(draft, passage["path"])) if cited_ids(sentence)
    )
    return {
        "claims": claims, "corrected": corrected, "reviewed": reviewed,
        "left": [{key: problem[key] for key in ("section", "sentence", "problem")} for problem in left],
    }


def order_sources(draft: dict, sources: list[dict], problems: list[dict]) -> None:
    """Number the sources in the order the brief cites them, with the ones it doesn't cite at the end."""
    paths = [passage["path"] for passage in writer.passages(draft)]
    order = list(dict.fromkeys(number for path in paths for number in cited_ids(writer.read(draft, path))))
    known = {source["id"] for source in sources}
    cited = [number for number in order if number in known]
    new_ids = {old: new for new, old in enumerate(cited + [source["id"] for source in sources if source["id"] not in cited], start=1)}

    def renumber(text):
        def rewrite(match):
            # A number that matches no source is dropped: there is nothing to link it to
            numbers = sorted(new_ids[int(value)] for value in match.group(1).split(",") if int(value) in new_ids)
            return f"[{', '.join(map(str, numbers))}]" if numbers else ""
        return re.sub(r"\s+(?=[.,;])", "", CITATION.sub(rewrite, text)).strip()

    for path in paths:
        writer.write(draft, path, renumber(writer.read(draft, path)))
    for problem in problems:
        problem["sentence"] = renumber(problem["sentence"])
        problem["problem"] = re.sub(r"(?<=\b[Ss]ource )\d+", lambda match: str(new_ids.get(int(match.group()), match.group())), problem["problem"])
    for source in sources:
        source["cited"] = source["id"] in cited
        source["id"] = new_ids[source["id"]]
    sources.sort(key=lambda source: source["id"])


def nothing_found(options: Options) -> str:
    if options.sites:
        return f"Nothing useful was found on {', '.join(options.sites)}. Try more websites, or search the whole web."
    if options.period != "any":
        return f"Nothing useful was published on this in the past {options.period}. Try a longer period."
    return "No useful sources were found. Try wording the topic differently."


def count(number: int, one: str, many: str = "") -> str:
    return f"{number} {one if number == 1 else many or one + 's'}"
