"""Merging two records of the same player.

A merge moves every match and event to the record that is kept, and hides the other one. Each row it
changes is written in merge_changes with its values before and after, so an undo can put it back.
"""

from dataclasses import astuple, dataclass, field
from datetime import date

from sqlalchemy import delete, func, insert, select, text, update
from sqlalchemy.orm import aliased

from app.matching import FULL_MATCH, Comparison, Details, compare, shared_matches
from app.models import Appearance, Event, Match, Merge, MergeChange, NotDuplicate, Player, Team
from app.players import Totals, totals_for

DETAILS = ("name", "date_of_birth", "team_id", "position", "shirt_number")


class MergeRefused(Exception):
    """The merge can't be done. Nothing was changed."""


class PlayerNotFound(Exception):
    """There is no player with that ID."""


@dataclass
class SharedMatch:
    """A match in which both records appear, on the same team."""
    match_id: int
    played_on: date
    home: str
    away: str
    kept_minutes: int
    merged_minutes: int
    # The most one player could have played
    length: int

    @property
    def suggested_minutes(self):
        """Both together if that fits in the match, as when a record was added halfway. Otherwise the longer one."""
        together = self.kept_minutes + self.merged_minutes
        return together if together <= self.length else max(self.kept_minutes, self.merged_minutes)


@dataclass
class Preview:
    kept: Player
    merged: Player
    comparison: Comparison
    shared: list[SharedMatch]
    # Details that only the other record has, so taking them loses nothing
    suggested_details: list[str]
    kept_totals: Totals
    merged_totals: Totals
    warnings: list[str] = field(default_factory=list)


def preview_merge(session, kept_id, merged_id):
    """What a merge would do. Changes nothing."""
    return prepare(session, kept_id, merged_id)


def merge_players(session, kept_id, merged_id, user, take_from_merged=(), minutes=None, reason=None):
    """Merge one record into another and return the log entry. The caller's transaction saves all of it or none.

    take_from_merged lists the details to copy from the hidden record. minutes maps the ID of every match
    in which both records appear to the minutes the player really played.
    """
    minutes = minutes or {}
    preview = prepare(session, kept_id, merged_id, lock=True)
    kept, merged = preview.kept, preview.merged
    check_minutes(preview.shared, minutes)

    # Without a reason from the user, the log keeps what made them look the same
    reason = reason or ", ".join(preview.comparison.reasons)
    # The time once the records are locked. Anything saved for them later is new, which undo needs to know
    merge = Merge(kept_player_id=kept_id, merged_player_id=merged_id, merged_by=user, reason=reason, created_at=func.clock_timestamp())
    session.add(merge)
    session.flush()
    changes = []

    def log(table, row_id, before, after):
        changes.append({"merge_id": merge.id, "table_name": table.__tablename__, "row_id": row_id, "before": before, "after": after})

    join_shared_matches(session, kept_id, merged_id, minutes, log)
    for table in (Appearance, Event):
        moved = session.scalars(update(table).where(table.player_id == merged_id).values(player_id=kept_id).returning(table.id))
        for row_id in moved.all():
            log(table, row_id, {"player_id": merged_id}, {"player_id": kept_id})

    changed = {name: getattr(merged, name) for name in take_from_merged if getattr(merged, name) != getattr(kept, name)}
    if changed:
        log(Player, kept_id, {name: as_json(getattr(kept, name)) for name in changed}, {name: as_json(value) for name, value in changed.items()})
        for name, value in changed.items():
            setattr(kept, name, value)
    log(Player, merged_id, {"merged_into_id": None}, {"merged_into_id": kept_id})
    merged.merged_into_id = kept_id
    session.flush()
    session.execute(insert(MergeChange), changes)

    check_nothing_lost(session, preview, minutes)
    return merge


def prepare(session, kept_id, merged_id, lock=False):
    if kept_id == merged_id:
        raise MergeRefused("Choose two different records")
    kept, merged = load_players(session, kept_id, merged_id, lock)
    for player in (kept, merged):
        if player.merged_into_id:
            raise MergeRefused(f"{player.name} (player {player.id}) has already been merged")

    pair = tuple(sorted((kept_id, merged_id)))
    together = shared_matches(session, [pair]).get(pair)
    if together and together.on_opposing_teams:
        raise MergeRefused("They played against each other, so they are two people")

    warnings = []
    decided = session.scalar(select(NotDuplicate).where(NotDuplicate.first_player_id == pair[0], NotDuplicate.second_player_id == pair[1]))
    if decided:
        warnings.append(f"{decided.decided_by} marked them as different people: {decided.reason}")
    if together and together.too_many_minutes:
        warnings.append("In one match they played longer together than one player could, so check they are the same person")

    totals = totals_for(session, pair)
    return Preview(
        kept=kept, merged=merged, comparison=compare(Details.of(kept), Details.of(merged), together),
        shared=find_shared(session, kept_id, merged_id), warnings=warnings,
        suggested_details=[name for name in DETAILS if getattr(kept, name) is None and getattr(merged, name) is not None],
        kept_totals=totals[kept_id], merged_totals=totals[merged_id],
    )


def load_players(session, kept_id, merged_id, lock):
    """Both players, kept one first. Locking them makes everyone else who wants to change them wait."""
    # Always lock the lower ID first, so two merges can't each hold what the other one needs
    query = select(Player).where(Player.id.in_((kept_id, merged_id))).order_by(Player.id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    players = {player.id: player for player in session.scalars(query)}
    for player_id in (kept_id, merged_id):
        if player_id not in players:
            raise PlayerNotFound(f"There is no player {player_id}")
    return players[kept_id], players[merged_id]


def find_shared(session, kept_id, merged_id):
    one, two, home, away = aliased(Appearance), aliased(Appearance), aliased(Team), aliased(Team)
    longest = select(func.max(Appearance.minutes)).where(Appearance.match_id == Match.id).scalar_subquery()
    rows = session.execute(
        select(Match.id, Match.played_on, home.name, away.name, one.minutes, two.minutes, func.greatest(longest, FULL_MATCH))
        .join(one, one.match_id == Match.id).join(two, two.match_id == Match.id)
        .join(home, home.id == Match.home_team_id).join(away, away.id == Match.away_team_id)
        .where(one.player_id == kept_id, two.player_id == merged_id)
        .order_by(Match.played_on, Match.id)
    )
    return [SharedMatch(*row) for row in rows]


def check_minutes(shared, minutes):
    if set(minutes) != {match.match_id for match in shared}:
        raise MergeRefused("Give the minutes for every match in which both records appear")
    for match in shared:
        if not 0 <= minutes[match.match_id] <= match.length:
            raise MergeRefused(f"{match.home} v {match.away} lasted {match.length} minutes, so the player can't have played {minutes[match.match_id]}")


def join_shared_matches(session, kept_id, merged_id, minutes, log):
    """Turn two appearances in one match into one. The events move later, with all the others."""
    rows = session.scalars(select(Appearance).where(Appearance.match_id.in_(minutes), Appearance.player_id.in_((kept_id, merged_id)))).all()
    for row in rows:
        if row.player_id == merged_id:
            log(Appearance, row.id, {name: as_json(getattr(row, name)) for name in ("match_id", "player_id", "team_id", "minutes", "created_at")}, None)
            session.execute(delete(Appearance).where(Appearance.id == row.id))
        elif row.minutes != minutes[row.match_id]:
            log(Appearance, row.id, {"minutes": row.minutes}, {"minutes": minutes[row.match_id]})
            row.minutes = minutes[row.match_id]
    session.flush()


def check_nothing_lost(session, preview, minutes):
    """Compare the new totals with what they should be, and stop the merge if anything is off."""
    check_events_have_appearances(session)
    expected = Totals(*(a + b for a, b in zip(astuple(preview.kept_totals), astuple(preview.merged_totals))))
    # A match in which both appear counts once, with the minutes that were given
    expected.matches -= len(preview.shared)
    expected.minutes += sum(minutes.values()) - sum(match.kept_minutes + match.merged_minutes for match in preview.shared)
    totals = totals_for(session, (preview.kept.id, preview.merged.id))
    if totals[preview.kept.id] != expected or totals[preview.merged.id] != Totals():
        raise RuntimeError(f"The totals don't add up after merging: expected {expected}, got {totals}")


def check_events_have_appearances(session):
    """Apply the database's rule now instead of when saving, so a problem stops the work here."""
    session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
    session.execute(text("SET CONSTRAINTS ALL DEFERRED"))


def as_json(value):
    return value.isoformat() if isinstance(value, date) else value


def mark_different(session, first_id, second_id, user, reason):
    """Record that two players are different people, so they are not flagged again."""
    if first_id == second_id:
        raise MergeRefused("Choose two different records")
    first_id, second_id = sorted((first_id, second_id))
    load_players(session, first_id, second_id, lock=False)
    known = select(NotDuplicate.id).where(NotDuplicate.first_player_id == first_id, NotDuplicate.second_player_id == second_id)
    if session.scalar(known) is None:
        session.add(NotDuplicate(first_player_id=first_id, second_player_id=second_id, reason=reason, decided_by=user))
        session.flush()
