"""One rule for each address of the API.

An address without a rule is closed, and tests/test_gateway.py fails until it gets one.
"""
from dataclasses import dataclass

from starlette.routing import Match, Mount


@dataclass(frozen=True)
class Rule:
    kind: str
    recorded: bool = True


DATA = Rule("data")
DOWNLOAD = Rule("download")
AI = Rule("ai")
DOCS = Rule("docs")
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
