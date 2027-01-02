"""One rule for each address of the API.

An address without a rule is closed, and tests/test_gateway.py fails until it gets one.
"""
from dataclasses import dataclass

from starlette.routing import Match, Mount


@dataclass(frozen=True)
class Limit:
    calls: int
    seconds: int
    message: str
    in_memory: bool = False


@dataclass(frozen=True)
class Rule:
    kind: str
    recorded: bool = True
    limit: Limit | None = None


# For each visitor, by network address. Many phones can share one address on a mobile network, so these are loose.
SEARCHES = Limit(120, 60, "That's a lot of searches in a short time.", in_memory=True)
DOWNLOADS = Limit(5, 60 * 60, "You can download 5 tables an hour.")
AI_QUESTIONS = Limit(20, 24 * 60 * 60, "You've reached the limit of 20 assistant answers a day. The rest of the app still works.")

DATA = Rule("data", limit=SEARCHES)
DOWNLOAD = Rule("download", limit=DOWNLOADS)
AI = Rule("ai", limit=AI_QUESTIONS)
DOCS = Rule("docs", limit=SEARCHES)
HEALTH = Rule("health", recorded=False)  # called every few seconds by the host
PAGE = Rule("page", recorded=False)      # the web page's own files

RULES = {
    "GET /health": HEALTH,
    "GET /openapi.json": DOCS,
    "GET /docs": DOCS,
    "GET /docs/oauth2-redirect": DOCS,
    "GET /redoc": DOCS,
    "GET /competitions": DATA,
    "GET /dashboard": DATA,
    "GET /styles": DATA,
    "GET /players": DATA,
    "GET /players/count": DATA,
    "GET /players/compare": DATA,
    "GET /players/leaderboard": DATA,
    "GET /players/suggest": DATA,
    "GET /players/table": DATA,
    "GET /players/table.csv": DOWNLOAD,
    "GET /players/{player_name}/profile": DATA,
    "GET /players/{player_name}/similar": DATA,
    "GET /players/{player_name}/report": DATA,
    "GET /scouting/roles": DATA,
    "GET /scouting/search": DATA,
    "GET /ai/status": DATA,
    "POST /ai/chat": AI,
    "POST /ai/verdict": AI,
}


def find_rule(routes, scope):
    """The address a request is for, as written in the code, and its rule.

    The address is "/players/{player_name}/report", never the name that was asked for.
    Anything that isn't an API address goes to the web page's files. The rule is None for an
    API address that nobody has given one.
    """
    for route in routes:
        if isinstance(route, Mount):
            continue
        if route.matches(scope)[0] == Match.FULL:
            method = "GET" if scope["method"] == "HEAD" else scope["method"]
            return route.path, RULES.get(f"{method} {route.path}")
    return None, PAGE
