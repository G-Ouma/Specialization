"""Undoing a merge.

The log in merge_changes says what each row held before and after the merge. A row that still holds the
"after" values is put back. A row that somebody changed since is left alone and reported.
"""

from dataclasses import astuple, dataclass, field
from datetime import date, datetime

from sqlalchemy import func, insert, or_, select, update
from sqlalchemy.orm import aliased

from app.merging import MergeRefused, as_json, check_events_have_appearances, load_players
from app.models import Appearance, Event, Match, Merge, MergeChange, Player, Team
from app.players import totals_for

HISTORY_LENGTH = 200
DETAIL_NAMES = {"name": "Name", "date_of_birth": "Date of birth", "team_id": "Club", "position": "Position", "shirt_number": "Shirt number"}


class MergeNotFound(Exception):
    """There is no merge with that ID."""


@dataclass
class AddedSince:
    """Something entered in a match after the merge, and the player it belongs to after the undo."""
    match_id: int
    played_on: date
    home: str
    away: str
    # True if the whole match is new, False if only events were added to an older one
    new_match: bool
    events: int
    player_id: int


@dataclass
class UndoReport:
    kept: Player
    restored: Player
    added_since: list[AddedSince] = field(default_factory=list)
    changed_since: list[str] = field(default_factory=list)


def undo_merge(session, merge_id, user, reason):
    """Put back what a merge changed. The caller's transaction saves all of it or none."""
    merge = session.scalar(select(Merge).where(Merge.id == merge_id).with_for_update().execution_options(populate_existing=True))
    if merge is None:
        raise MergeNotFound(f"There is no merge {merge_id}")
    if merge.undone_at:
        raise MergeRefused(f"{merge.undone_by} has already undone this merge")
    kept, merged = load_players(session, merge.kept_player_id, merge.merged_player_id, lock=True)
    check_newest(session, merge)

    before = totals_for(session, [kept.id])[kept.id]
    report = UndoReport(kept, merged)
    changes = session.scalars(select(MergeChange).where(MergeChange.merge_id == merge.id).order_by(MergeChange.id)).all()

    def of(table):
        return [change for change in changes if change.table_name == table.__tablename__]

    put_back = restore_appearances(session, kept.id, of(Appearance), report)
    restore_events(session, merge, of(Event), report)
    report.added_since = find_added_since(session, merge)
    restore_details(session, kept, of(Player), report)
    merged.merged_into_id = None
    merge.undone_at, merge.undone_by, merge.undo_reason = func.clock_timestamp(), user, reason
    session.flush()

    check_events_have_appearances(session)
    check_nothing_lost(session, before, kept.id, merged.id, put_back)
    return report


def check_newest(session, merge):
    """Merges build on each other, so only the newest one on a player can be undone."""
    players = (merge.kept_player_id, merge.merged_player_id)
    newer = session.scalar(
        select(Merge)
        .where(Merge.id > merge.id, Merge.undone_at.is_(None), or_(Merge.kept_player_id.in_(players), Merge.merged_player_id.in_(players)))
        .order_by(Merge.id.desc()).limit(1)
    )
    if newer:
        raise MergeRefused(f"One of these players was merged again later. Undo merge {newer.id} first")


def restore_appearances(session, kept_id, changes, report):
    """Returns how many matches count twice again, because both records were in them."""
    current = {row.id: row for row in session.scalars(select(Appearance).where(Appearance.id.in_([change.row_id for change in changes])))}
    put_back = 0
    for change in changes:
        row = current.get(change.row_id)
        if change.after is None:
            values = dict(change.before)
            if "created_at" in values:
                values["created_at"] = datetime.fromisoformat(values["created_at"])
            session.execute(insert(Appearance).values(id=change.row_id, **values))
            put_back += 1
        elif row is None:
            report.changed_since.append("An appearance that was moved has been deleted since, so it can't be put back")
        elif "minutes" in change.after and row.minutes != change.after["minutes"]:
            report.changed_since.append(
                f"Minutes in {match_name(session, row.match_id)} are now {row.minutes}. They stay, instead of going back to {change.before['minutes']}"
            )
        elif "player_id" in change.after and row.player_id != kept_id:
            report.changed_since.append(f"The appearance in {match_name(session, row.match_id)} was given to another player since, so it stays there")
        else:
            for name, value in change.before.items():
                setattr(row, name, value)
    session.flush()
    return put_back


def restore_events(session, merge, changes, report):
    kept_id, merged_id = merge.kept_player_id, merge.merged_player_id
    ids = [change.row_id for change in changes]
    # Events that were given to somebody else since, such as a shot on the wrong player, stay where they are
    restored = session.scalars(update(Event).where(Event.id.in_(ids), Event.player_id == kept_id).values(player_id=merged_id).returning(Event.id)).all()
    left = len(ids) - len(restored)
    if left:
        report.changed_since.append(f"{left} moved event{'s were' if left > 1 else ' was'} corrected or deleted since, so {'they stay' if left > 1 else 'it stays'} that way")

    # An event added since the merge has to follow its match, because an event needs an appearance
    in_match = select(Appearance.id).where(Appearance.match_id == Event.match_id)
    session.execute(
        update(Event)
        .where(Event.player_id == kept_id, ~in_match.where(Appearance.player_id == kept_id).exists(), in_match.where(Appearance.player_id == merged_id).exists())
        .values(player_id=merged_id),
        execution_options={"synchronize_session": False},
    )


def restore_details(session, kept, changes, report):
    for change in changes:
        if change.row_id != kept.id:
            continue
        for name, old in change.before.items():
            now = getattr(kept, name)
            if as_json(now) == change.after[name]:
                setattr(kept, name, date.fromisoformat(old) if old and name == "date_of_birth" else old)
            else:
                report.changed_since.append(
                    f"{DETAIL_NAMES[name]} is now {in_words(session, name, now)}. It stays, instead of going back to {in_words(session, name, old)}"
                )


def in_words(session, name, value):
    if value is None:
        return "empty"
    if name == "team_id":
        return session.get(Team, value).name
    return str(as_json(value))


def match_name(session, match_id):
    home, away = aliased(Team), aliased(Team)
    query = select(home.name, away.name).select_from(Match).join(home, home.id == Match.home_team_id).join(away, away.id == Match.away_team_id)
    return " v ".join(session.execute(query.where(Match.id == match_id)).one())


def find_added_since(session, merge):
    """Matches and events entered for these players after the merge, for a person to check."""
    home, away = aliased(Team), aliased(Team)
    new_match = Appearance.created_at > merge.created_at
    events = (
        select(func.count()).where(Event.match_id == Appearance.match_id, Event.player_id == Appearance.player_id, Event.created_at > merge.created_at)
        .correlate(Appearance).scalar_subquery()
    )
    rows = session.execute(
        select(Match.id, Match.played_on, home.name, away.name, new_match, events, Appearance.player_id)
        .join(Appearance, Appearance.match_id == Match.id)
        .join(home, home.id == Match.home_team_id).join(away, away.id == Match.away_team_id)
        .where(Appearance.player_id.in_((merge.kept_player_id, merge.merged_player_id)), or_(new_match, events > 0))
        .order_by(Match.played_on, Match.id)
    )
    return [AddedSince(*row) for row in rows]


def check_nothing_lost(session, before, kept_id, merged_id, put_back):
    """The two players together must still have everything the merged record had."""
    totals = totals_for(session, [kept_id, merged_id])
    _, _, *events = (a + b for a, b in zip(astuple(totals[kept_id]), astuple(totals[merged_id])))
    matches = totals[kept_id].matches + totals[merged_id].matches
    if events != list(astuple(before)[2:]) or matches != before.matches + put_back:
        raise RuntimeError(f"The totals don't add up after undoing: had {before}, got {totals}")


def merge_history(session):
    """The latest merges, newest first."""
    kept, merged = aliased(Player), aliased(Player)
    # If the kept record took the other one's name, show the name it had before
    old_name = select(MergeChange.before["name"].astext).where(
        MergeChange.merge_id == Merge.id, MergeChange.table_name == Player.__tablename__, MergeChange.row_id == Merge.kept_player_id,
    ).scalar_subquery()
    rows = session.execute(
        select(
            Merge.id, kept.id.label("kept_id"), func.coalesce(old_name, kept.name).label("kept_name"), merged.id.label("merged_id"), merged.name.label("merged_name"),
            Merge.merged_by, Merge.created_at, Merge.reason, Merge.undone_at, Merge.undone_by, Merge.undo_reason,
        )
        .join(kept, kept.id == Merge.kept_player_id).join(merged, merged.id == Merge.merged_player_id)
        .order_by(Merge.id.desc()).limit(HISTORY_LENGTH)
    )
    return [dict(row) for row in rows.mappings()]
