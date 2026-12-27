"""The API and the page. Run it with: uvicorn app.main:app --reload"""

from pathlib import Path
from typing import Annotated, get_args

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.matching import find_lookalikes, find_suspected_pairs
from app.merging import MergeRefused, PlayerNotFound, mark_different, merge_players, preview_merge
from app.models import Team
from app.players import PossibleDuplicate, add_player, current_player, details_from, record_event, totals_for
from app.schemas import (
    REVIEWERS, AddedSinceOut, CheckOut, DuplicatesOut, DuplicateWarning, EventOut, HistoryOut, LookalikeOut, MergeOut, MergePair, MergeRecord,
    MergeRequest, NewEvent, NewPlayer, NotTheSame, OptionsOut, PlayerDetails, PlayerOut, Position, PreviewOut, SharedMatchOut, SuspectedPairOut,
    TeamOut, TotalsOut, UndoOut, UndoRequest, User,
)
from app.undoing import MergeNotFound, merge_history, undo_merge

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


@app.exception_handler(MergeRefused)
def merge_refused(request: Request, error: MergeRefused):
    return JSONResponse({"detail": str(error)}, status_code=409)


@app.exception_handler(MergeNotFound)
@app.exception_handler(PlayerNotFound)
def not_found(request: Request, error: Exception):
    return JSONResponse({"detail": str(error)}, status_code=404)


def players_out(session, players):
    players = list(players)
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


def check_reviewer(user):
    if user not in REVIEWERS:
        raise HTTPException(403, f"Only a reviewer can do this. The reviewer is {' or '.join(REVIEWERS)}.")


@app.get("/options")
def options(session: Database) -> OptionsOut:
    """The clubs, positions and users to choose from."""
    teams = [TeamOut.model_validate(team) for team in session.scalars(select(Team).order_by(Team.name))]
    return OptionsOut(teams=teams, positions=get_args(Position), users=get_args(User), reviewers=REVIEWERS)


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


@app.get("/duplicates")
def suspected_duplicates(session: Database) -> DuplicatesOut:
    """Pairs of existing players who look like the same person, strongest first."""
    pairs = find_suspected_pairs(session)
    everyone = {player.id: player for pair in pairs for player in (pair.first, pair.second)}
    players = {player.id: player for player in players_out(session, everyone.values())}
    return DuplicatesOut(pairs=[
        SuspectedPairOut(first=players[pair.first.id], second=players[pair.second.id], level=pair.comparison.level, reasons=pair.comparison.reasons)
        for pair in pairs
    ])


@app.post("/duplicates/dismiss", status_code=204)
def dismiss_pair(pair: NotTheSame, session: Database) -> None:
    """Mark two players as different people, so the pair is not flagged again."""
    check_reviewer(pair.user)
    mark_different(session, pair.first_id, pair.second_id, pair.user, pair.reason)


@app.post("/merges/preview")
def preview(pair: MergePair, session: Database) -> PreviewOut:
    """Show what a merge would do. Nothing is saved."""
    result = preview_merge(session, pair.keep_id, pair.merge_id)
    kept, merged = players_out(session, [result.kept, result.merged])
    return PreviewOut(
        kept=kept, merged=merged, level=result.comparison.level, reasons=result.comparison.reasons, warnings=result.warnings,
        suggested_details=result.suggested_details, shared=[SharedMatchOut.model_validate(match) for match in result.shared],
    )


@app.post("/merges", status_code=201)
def merge(wanted: MergeRequest, session: Database) -> MergeOut:
    """Merge one record into another. Either all of it is saved or none of it."""
    check_reviewer(wanted.user)
    done = merge_players(session, wanted.keep_id, wanted.merge_id, wanted.user, wanted.take_from_merged, wanted.minutes, wanted.reason)
    return MergeOut(merge_id=done.id, player=players_out(session, [current_player(session, wanted.keep_id)])[0])


@app.get("/merges")
def history(session: Database) -> HistoryOut:
    """The latest merges, newest first."""
    return HistoryOut(merges=[MergeRecord(**row) for row in merge_history(session)])


def undo_out(session, report):
    kept, restored = players_out(session, [report.kept, report.restored])
    return UndoOut(
        kept=kept, restored=restored, changed_since=report.changed_since,
        added_since=[AddedSinceOut.model_validate(item) for item in report.added_since],
    )


@app.post("/merges/{merge_id}/undo/preview")
def preview_undo(merge_id: int, session: Database) -> UndoOut:
    """Show what an undo would do, by doing it and cancelling it. Nothing is saved."""
    with session.begin_nested() as trial:
        result = undo_out(session, undo_merge(session, merge_id, "Preview", "Preview"))
        trial.rollback()
    return result


@app.post("/merges/{merge_id}/undo")
def undo(merge_id: int, wanted: UndoRequest, session: Database) -> UndoOut:
    """Put back everything a merge changed. Either all of it is saved or none of it."""
    check_reviewer(wanted.user)
    return undo_out(session, undo_merge(session, merge_id, wanted.user, wanted.reason))


@app.post("/matches/{match_id}/events", status_code=201)
def add_event(match_id: int, new: NewEvent, session: Database) -> EventOut:
    """Record something a player did. An event for a merged record goes to the one that was kept."""
    event = record_event(session, match_id, new.player_id, new.kind, new.minute)
    if event is None:
        raise HTTPException(404, "That player did not appear in that match")
    return EventOut(id=event.id, match_id=event.match_id, player_id=event.player_id, kind=event.kind, minute=event.minute)


app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent.parent / "frontend", html=True), name="frontend")
