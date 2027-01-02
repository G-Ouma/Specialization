from fastapi import FastAPI, HTTPException, Depends, Query
from pydantic import BaseModel

from app.database import SessionLocal
from app.gateway.layer import Gateway

from app.queries import search_players, count_players, get_dashboard_stats, get_player_profile, get_competitions
from app.queries import compare_players, suggest_players
from app.queries import get_player_leaderboard
from app.queries import calculate_player_percentiles, is_qualified, DEFAULT_MINIMUM_MINUTES

from app.schemas import PlayerResponse, PlayerProfileResponse
from app.report import get_scout_report
from app.similarity import find_similar_players, SIMILAR_MINIMUM_MINUTES
from app.scouting import find_candidates, list_roles, SCOUTING_MINIMUM_MINUTES
from app.styles import list_styles
from app.player_table import search_table, table_csv
from app.assistant import AssistantError, assistant_enabled, chat, make_client
from app.verdict import write_verdict
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles


app = FastAPI(
    title="Football Scouting Intelligence API",
    description="API for searching, comparing and analysing football players.",
    version="2.0.0"
)
app.add_middleware(Gateway)


def get_session_factory():
    return SessionLocal


@app.get("/health")
def home():
    return {"message": "Football Scouting Intelligence API is running!"}


@app.get("/players", response_model=list[PlayerResponse])
def get_players(
    name: str | None = None,
    position: str | None = None,
    minimum_goals: int | None = Query(default=None, ge=0),
    minimum_assists: int | None = Query(default=None, ge=0),
    competition: str | None = None,
    season: str | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
    session_factory=Depends(get_session_factory)
):
    results = search_players(
        name=name,
        position=position,
        minimum_goals=minimum_goals,
        minimum_assists=minimum_assists,
        competition=competition,
        season=season,
        skip=skip,
        limit=limit,
        session_factory=session_factory
    )

    identity = {"name", "position", "team", "competition", "country", "season"}

    return [
        {
            "name": player.name,
            "position": statistics.position or player.position,
            "team": team.name,
            "competition": competition_row.name,
            "country": competition_row.country,
            "season": season_row.name,
            **{column: getattr(statistics, column) for column in PlayerResponse.model_fields if column not in identity}
        } for player, statistics, team, competition_row, season_row in results
    ]


@app.get("/players/count")
def get_players_count(name:str|None=None, position:str|None=None, minimum_goals:int|None=Query(default=None, ge=0), minimum_assists:int|None=Query(default=None, ge=0), competition:str|None=None, season:str|None=None, session_factory=Depends(get_session_factory)):
    return {"total": count_players(name=name, position=position, minimum_goals=minimum_goals, minimum_assists=minimum_assists, competition=competition, season=season, session_factory=session_factory)}


@app.get("/competitions")
def competitions(session_factory=Depends(get_session_factory)):
    """Competitions and seasons that have player data, for filters."""
    return get_competitions(session_factory=session_factory)


@app.get("/dashboard")
def dashboard(session_factory=Depends(get_session_factory)):
    return get_dashboard_stats(session_factory=session_factory)


@app.get(
    "/players/compare",
    responses={
        400: {"description": "Invalid or ambiguous player selection"},
        404: {"description": "Player not found"},
    },
)
def compare_two_players(player1:str, player2:str, mode:str="combined", comparison_type:str="same-position", competition:str|None=None, season:str|None=None, team:str|None=None, session_factory=Depends(get_session_factory)):
    try:
        results = compare_players(player1, player2, mode=mode, comparison_type=comparison_type, competition=competition, season=season, team=team, session_factory=session_factory)
        with session_factory() as session:
            return [
                {
                    "name": player.name,
                    "position": player.position,
                    **statistics,
                    "minimum_minutes": DEFAULT_MINIMUM_MINUTES,
                    "minutes_qualified": is_qualified(statistics),
                    "percentiles": calculate_player_percentiles(session, player, competition, season, team)
                }
                for player, statistics in results
            ]
    except ValueError as error:
        message = str(error)
        if message.startswith("No player found"):
            status_code = 404
        else:
            status_code = 400
        raise HTTPException(status_code=status_code, detail=message)


@app.get("/players/{player_name}/profile", response_model=PlayerProfileResponse)
def player_profile(player_name: str, session_factory=Depends(get_session_factory)):
    profile = get_player_profile(player_name, session_factory=session_factory)

    if profile is None:
        raise HTTPException(
            status_code=404,
            detail="Player not found."
        )

    return profile


@app.get("/players/leaderboard")
def player_leaderboard(
    statistic: str = "goals",
    limit: int = Query(default=10, ge=1, le=100),
    position: str | None = None,
    minimum_minutes: int | None = Query(default=None, ge=0),
    competition: str | None = None,
    season: str | None = None,
    session_factory=Depends(get_session_factory)
):
    try:
        results = get_player_leaderboard(statistic=statistic, limit=limit, position=position, minimum_minutes=minimum_minutes, competition=competition, season=season, session_factory=session_factory)

        return [
            {
                "name": player.name,
                "position": statistics.position or player.position,
                "team": team.name,
                "competition": competition_row.name,
                "season": season_row.name,
                "statistic": statistic,
                "value": getattr(statistics, statistic),
                "minutes": statistics.estimated_minutes
            }
            for player, statistics, team, competition_row, season_row in results
        ]

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.get("/styles")
def playing_styles():
    """The playing styles the clustering model sorts players into, with the positions each covers."""
    return list_styles()


def table_filters(
    name: str | None = None,
    position: str | None = None,
    competition: str | None = None,
    season: str | None = None,
    exclude_competition: str | None = None,
    nationality: str | None = None,
    minimum_minutes: int = Query(default=DEFAULT_MINIMUM_MINUTES, ge=0),
    top: list[str] = Query(default=[], description="e.g. goals_per_90:25 for the top 25% at scoring"),
    style: str | None = Query(default=None, description="A key from /styles, e.g. target_man"),
    sort: str = "goals",
    order: str = Query(default="desc", pattern="^(asc|desc)$"),
):
    return {
        "name": name, "position": position, "competition": competition, "season": season,
        "exclude_competition": exclude_competition, "nationality": nationality,
        "minimum_minutes": minimum_minutes, "at_least": top, "style": style, "sort": sort, "order": order,
    }


@app.get("/players/table")
def player_table(
    filters: dict = Depends(table_filters),
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session_factory=Depends(get_session_factory),
):
    """Every player with stats and percentiles: filter, sort and page."""
    try:
        return search_table(limit=limit, offset=offset, session_factory=session_factory, **filters)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.get("/players/table.csv")
def player_table_csv(
    filters: dict = Depends(table_filters),
    columns: list[str] = Query(default=[]),
    session_factory=Depends(get_session_factory),
):
    """The same table as a CSV download, every matching row."""
    try:
        text = table_csv(columns=columns or None, session_factory=session_factory, **filters)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return Response(text, media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="players.csv"'})


@app.get("/players/suggest")
def player_suggestions(q: str = "", limit: int = Query(default=8, ge=1, le=20), session_factory=Depends(get_session_factory)):
    """Player names for a type-ahead box. Accents and case are ignored."""
    return suggest_players(q, limit=limit, session_factory=session_factory)


@app.get("/players/{player_name}/similar")
def similar_players(
    player_name: str,
    limit: int = Query(default=10, ge=1, le=50),
    competition: str | None = None,
    exclude_competition: str | None = None,
    include_same_team: bool = False,
    same_style: bool = False,
    minimum_minutes: int = Query(default=SIMILAR_MINIMUM_MINUTES, ge=0),
    session_factory=Depends(get_session_factory),
):
    """Players with the closest style, from any league. Each match says why in plain words."""
    try:
        result = find_similar_players(
            player_name,
            limit=limit,
            competition=competition,
            exclude_competition=exclude_competition,
            include_same_team=include_same_team,
            same_style=same_style,
            minimum_minutes=minimum_minutes,
            session_factory=session_factory,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    if result is None:
        raise HTTPException(status_code=404, detail="Player not found")
    return result


@app.get("/players/{player_name}/report")
def player_report(player_name: str, session_factory=Depends(get_session_factory)):
    """A one-page scout report in plain words: summary, strengths, watch-outs and ratings."""
    report = get_scout_report(player_name, session_factory=session_factory)
    if report is None:
        raise HTTPException(status_code=404, detail="Player not found")
    return report


@app.get("/scouting/roles")
def scouting_roles():
    """Roles a club can search for, with the positions and metrics behind each."""
    return list_roles()


@app.get("/scouting/search")
def scouting_search(
    role: str = "goalscorer",
    competition: str | None = None,
    season: str | None = None,
    exclude_competition: str | None = None,
    nationality: str | None = None,
    position: str | None = None,
    minimum_minutes: int = Query(default=SCOUTING_MINIMUM_MINUTES, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    hidden_gems: bool = False,
    session_factory=Depends(get_session_factory)
):
    """Candidates for a squad gap, scored on the role's metrics within their own league."""
    try:
        return find_candidates(
            role, competition=competition, season=season, exclude_competition=exclude_competition,
            nationality=nationality, position=position, minimum_minutes=minimum_minutes, limit=limit,
            hidden_gems=hidden_gems, session_factory=session_factory
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


def get_ai_client():
    return make_client()


class ChatMessage(BaseModel):
    role: str
    content: str


class ShortlistEntry(BaseModel):
    name: str
    need: str | None = None


class ChatRequest(BaseModel):
    messages: list[ChatMessage]
    page: str | None = None
    shortlist: list[ShortlistEntry] = []


@app.get("/ai/status")
def ai_status():
    """Whether the scout assistant is switched on, so the page knows to show its button."""
    return {"enabled": assistant_enabled()}


@app.post("/ai/chat")
def ai_chat(request: ChatRequest, client=Depends(get_ai_client), session_factory=Depends(get_session_factory)):
    """One turn of the scout assistant: the conversation so far in, a reply and page actions out."""
    try:
        return chat(
            [message.model_dump() for message in request.messages], client, page=request.page,
            shortlist=[entry.model_dump() for entry in request.shortlist], session_factory=session_factory,
        )
    except AssistantError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error))


class VerdictRequest(BaseModel):
    players: list[str]
    needs: list[str] = []
    styles: list[str] = []
    extra: str = ""


@app.post("/ai/verdict")
def ai_verdict(request: VerdictRequest, client=Depends(get_ai_client), session_factory=Depends(get_session_factory)):
    """A written "who should we sign and why" for the coach report, from the players' own ratings."""
    try:
        return write_verdict(request.players, client, needs=request.needs, styles=request.styles, extra=request.extra,
                             session_factory=session_factory)
    except AssistantError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error))


class FrontendFiles(StaticFiles):
    """Serve the web page, asking browsers to check for a new version each time.

    Without this, a browser can keep yesterday's script after a deploy and mix it with today's page.
    The check is cheap: an unchanged file comes back as a short 304 Not Modified.
    """

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


app.mount("/", FrontendFiles(directory="frontend", html=True), name="frontend")