"""The API and the page. Run it with: uvicorn app.main:app --reload"""

from pathlib import Path
from typing import Annotated, get_args

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.matching import find_lookalikes
from app.models import Team
from app.players import PossibleDuplicate, add_player, current_player, details_from, totals_for
from app.schemas import CheckOut, DuplicateWarning, LookalikeOut, NewPlayer, OptionsOut, PlayerDetails, PlayerOut, Position, TeamOut, TotalsOut, User

app = FastAPI(title="Duplicate Player Finder")


def get_session():
    """One transaction per request: saved if everything worked, otherwise cancelled."""
    with SessionLocal.begin() as session:
        yield session


# "function" ends the transaction before the reply is sent, so nobody is told "added" too early
Database = Annotated[Session, Depends(get_session, scope="function")]


@app.exception_handler(PossibleDuplicate)
def possible_duplicate(request: Request, error: PossibleDuplicate):
    return JSONResponse(DuplicateWarning(detail=str(error), lookalikes=error.lookalikes).model_dump(mode="json"), status_code=409)


def players_out(session, players):
    teams = dict(session.execute(select(Team.id, Team.name).where(Team.id.in_({player.team_id for player in players}))).all())
    totals = totals_for(session, [player.id for player in players])
    return [
        PlayerOut(
            id=player.id, name=player.name, date_of_birth=player.date_of_birth, team=teams.get(player.team_id),
            position=player.position, shirt_number=player.shirt_number, totals=TotalsOut.model_validate(totals[player.id]),
        )
        for player in players
    ]


def lookalikes_out(session, lookalikes):
    players = players_out(session, [item.player for item in lookalikes])
    return [LookalikeOut(player=player, level=item.comparison.level, reasons=item.comparison.reasons) for player, item in zip(players, lookalikes)]


def check_team(session, team_id):
    if team_id is not None and session.get(Team, team_id) is None:
        raise HTTPException(422, "There is no club with that ID")


@app.get("/options")
def options(session: Database) -> OptionsOut:
    """The clubs, positions and users to choose from."""
    teams = [TeamOut.model_validate(team) for team in session.scalars(select(Team).order_by(Team.name))]
    return OptionsOut(teams=teams, positions=get_args(Position), users=get_args(User))


@app.post("/players/check")
def check_player(details: PlayerDetails, session: Database) -> CheckOut:
    """Show existing players who look like this one. Nothing is saved."""
    check_team(session, details.team_id)
    return CheckOut(lookalikes=lookalikes_out(session, find_lookalikes(session, details_from(details))))


@app.post("/players", status_code=201, responses={409: {"model": DuplicateWarning, "description": "Likely already in the system"}})
def create_player(new: NewPlayer, session: Database) -> PlayerOut:
    """Add a player. If someone there is likely the same person, nothing is saved until the user says otherwise."""
    check_team(session, new.team_id)
    try:
        player = add_player(session, details_from(new), {item.player_id: item.reason for item in new.different_from}, new.user)
    except PossibleDuplicate as error:
        # Prepare the reply here, while the transaction is still open
        error.lookalikes = lookalikes_out(session, error.lookalikes)
        raise
    return players_out(session, [player])[0]


@app.get("/players/{player_id}")
def read_player(player_id: int, session: Database) -> PlayerOut:
    """A player with their totals. The ID of a merged record leads to the one that was kept."""
    player = current_player(session, player_id)
    if player is None:
        raise HTTPException(404, "There is no player with that ID")
    return players_out(session, [player])[0]


app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent.parent / "frontend", html=True), name="frontend")
