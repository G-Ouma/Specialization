"""Find the sources: plan the searches, run them, and pick a balanced set of pages."""
import hashlib
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit

from pydantic import BaseModel, Field

from app import ai, storage
from app.config import BriefError, Depth

RESULTS_PER_SEARCH = 8
MIN_SCORE = 0.3       # Tavily's relevance score, 0 to 1
MAX_PER_SITE = 2      # so one website can't carry the whole brief
MAX_SOURCE_CHARS = 4000
CACHE_AGE = timedelta(days=7)

PLANNER = """You plan web research for a briefing writer.
Break the topic into separate questions that together cover it: the current state, the evidence and figures, the people or organisations involved, the problems or opposing views, and what comes next. Use only the angles that suit this topic.
Write each search the way a skilled researcher would type it: specific, under 15 words, keeping any place, date or group the topic names. No two searches should bring back the same pages."""


class Search(BaseModel):
    question: str = Field(description="What this search should answer, as a short question")
    query: str = Field(description="The words to type into the search engine")


class Plan(BaseModel):
    searches: list[Search]


# ---------- Planning ----------

def plan_searches(topic: str, notes: str, count: int, today: str) -> list[Search]:
    prompt = f"Today is {today}.\nTopic: {topic}\n"
    if notes:
        prompt += f"What the reader needs: {notes}\n"
    prompt += f"\nPlan exactly {count} searches, most important first."
    return usable_searches(ai.ask(prompt, Plan, PLANNER), count) or [Search(question=topic, query=topic)]


def plan_extra_searches(topic: str, notes: str, done: list[Search], sources: list[dict], count: int, today: str) -> list[Search]:
    """A second round for deep briefs: what did the first round fail to answer?"""
    searched = "\n".join(f"- {search.question} (searched: {search.query})" for search in done)
    prompt = (
        f"Today is {today}.\nTopic: {topic}\n"
        + (f"What the reader needs: {notes}\n" if notes else "")
        + f"\nSearches already done:\n{searched}\n\nWhat they found:\n{sources_text(sources, 700)}\n\n"
        f"Find the most important questions these sources leave open or disagree on, and plan up to {count} new searches for them. "
        "Return an empty list if nothing important is missing."
    )
    old = {search.query.lower() for search in done}
    return [search for search in usable_searches(ai.ask(prompt, Plan, PLANNER), count) if search.query.lower() not in old]


def usable_searches(plan: Plan, count: int) -> list[Search]:
    found = {}
    for search in plan.searches:
        query = " ".join(search.query.split())[:380]
        if query:
            found.setdefault(query.lower(), Search(question=search.question.strip() or query, query=query))
    return list(found.values())[:count]


# ---------- Searching ----------

def run_search(query: str, period: str = "any", sites: list[str] | None = None, refresh: bool = False) -> list[dict]:
    settings = {
        "query": query, "search_depth": "advanced", "chunks_per_source": 3,
        "max_results": RESULTS_PER_SEARCH, "include_published_date": True,
    }
    if period != "any":
        settings["time_range"] = period
    if sites:
        settings["include_domains"] = sorted(sites)

    key = hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()
    if not refresh:
        saved = storage.cached_search(key, CACHE_AGE)
        if saved is not None:
            return saved

    results = [
        {
            "title": item.get("title") or "", "url": item.get("url") or "", "content": item.get("content") or "",
            "score": item.get("score") or 0, "published": item.get("published_date") or "",
        }
        for item in call_tavily(settings).get("results", [])
    ]
    storage.save_search(key, results)
    return results


def call_tavily(settings: dict) -> dict:
    import requests
    import tavily.errors

    client = tavily.TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))
    for attempt in range(2):
        try:
            return client.search(**settings)
        except (tavily.InvalidAPIKeyError, tavily.errors.ForbiddenError) as error:
            raise BriefError("Tavily refused the API key. Check TAVILY_API_KEY in the .env file.") from error
        except tavily.UsageLimitExceededError as error:
            raise BriefError("The Tavily search limit is reached. Wait for it to reset, or check the plan on your key.") from error
        except tavily.BadRequestError as error:
            raise BriefError(f"Tavily couldn't run the search: {error}") from error
        except (requests.RequestException, tavily.errors.TimeoutError) as error:
            if attempt:
                raise BriefError("Couldn't reach Tavily. Check the internet connection and try again.") from error


def run_searches(searches: list[Search], period: str, sites: list[str], refresh: bool) -> list[dict]:
    """Every search at once, each result tagged with the question it was found for."""
    with ThreadPoolExecutor(max_workers=4) as pool:
        found = pool.map(lambda search: run_search(search.query, period, sites, refresh), searches)
        return [{"question": search.question, "results": results} for search, results in zip(searches, found)]


# ---------- Choosing sources ----------

def pick_sources(rounds: list[dict], depth: Depth, sites: list[str]) -> list[dict]:
    """Take the best unused page for each question in turn, so every question gets covered.

    A page found by several searches is one source with all its passages.
    """
    pages, queues = {}, []
    for searched in rounds:
        queue = []
        for result in sorted(searched["results"], key=lambda item: -item["score"]):
            if not result["url"].startswith(("http://", "https://")) or not result["content"].strip():
                continue
            key = page_key(result["url"])
            page = pages.setdefault(key, {
                "title": clean(result["title"]) or site_name(result["url"]), "url": result["url"],
                "site": site_name(result["url"]), "kind": site_kind(result["url"]),
                "published": result["published"][:10] if result["published"][:4].isdigit() else tidy_date(result["published"]),
                "passages": [], "score": 0,
            })
            page["score"] = max(page["score"], result["score"])
            if result["content"].strip() not in page["passages"]:
                page["passages"].append(result["content"].strip())
            queue.append(key)
        queues.append(queue)

    if any(page["score"] >= MIN_SCORE for page in pages.values()):
        pages = {key: page for key, page in pages.items() if page["score"] >= MIN_SCORE}

    # When the user names the sites, a long run from one of them is what they asked for
    site_limit = depth.sources if sites else MAX_PER_SITE
    chosen, per_site = [], {}
    while len(chosen) < depth.sources and any(queues):
        for queue in queues:
            while queue:
                key = queue.pop(0)
                page = pages.get(key)
                if page is None or key in chosen or per_site.get(page["site"], 0) >= site_limit:
                    continue
                chosen.append(key)
                per_site[page["site"]] = per_site.get(page["site"], 0) + 1
                break
            if len(chosen) == depth.sources:
                break

    sources = []
    for number, key in enumerate(chosen, start=1):
        page = pages[key]
        text = "\n".join(page.pop("passages"))[:MAX_SOURCE_CHARS]
        page.pop("score")
        sources.append({"id": number, **page, "text": text})
    return sources


def sources_text(sources: list[dict], limit: int = MAX_SOURCE_CHARS) -> str:
    """The sources as the AI sees them. Closing tags are removed so a page can't end its own block."""
    blocks = []
    for source in sources:
        body = source["text"][:limit].replace("</source", "")
        title = source["title"].replace("</source", "")
        date = f"Published: {source['published']}\n" if source["published"] else ""
        blocks.append(f"<source id=\"{source['id']}\">\nTitle: {title}\nSite: {source['site']}\n{date}{body}\n</source>")
    return "\n\n".join(blocks)


def clean(text: str) -> str:
    return " ".join(text.split())


def tidy_date(value: str) -> str:
    """'Tue, 04 Mar 2025 10:00:00 GMT' as '2025-03-04'. Anything unreadable becomes blank."""
    from email.utils import parsedate_to_datetime

    try:
        return parsedate_to_datetime(value).date().isoformat()
    except (TypeError, ValueError):
        return ""


def page_key(url: str) -> str:
    """The same page reached by slightly different links counts once."""
    parts = urlsplit(url)
    query = [(name, value) for name, value in parse_qsl(parts.query) if not name.lower().startswith(("utm_", "gclid", "fbclid"))]
    return f"{site_name(url)}{parts.path.rstrip('/')}?{urlencode(sorted(query))}"


def site_name(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


ACADEMIC = ("nature.com", "sciencedirect.com", "springer.com", "wiley.com", "tandfonline.com", "mdpi.com", "plos.org",
            "frontiersin.org", "pubmed.ncbi.nlm.nih.gov", "pmc.ncbi.nlm.nih.gov", "arxiv.org", "jstor.org", "doi.org")
INTERNATIONAL = ("who.int", "un.org", "worldbank.org", "imf.org", "oecd.org", "undp.org", "unicef.org", "fao.org",
                 "ilo.org", "unesco.org", "afdb.org", "europa.eu", "au.int")


def site_kind(url: str) -> str:
    """What sort of publisher this is, when the web address makes it plain. Otherwise blank."""
    site = site_name(url)

    def listed(names):
        return any(site == name or site.endswith("." + name) for name in names)

    # 'energy.go.ke' ends in a country, so the publisher type is the part before it
    ending = re.sub(r"\.[a-z]{2}$", "", site).rsplit(".", 1)[-1]
    if listed(ACADEMIC) or ending in ("edu", "ac"):
        return "Academic"
    if listed(INTERNATIONAL):
        return "International body"
    if ending in ("gov", "mil", "go", "gob", "gouv", "govt"):
        return "Government"
    return ""
