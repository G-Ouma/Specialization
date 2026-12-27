"""Adding and reading players."""

from dataclasses import dataclass

from sqlalchemy import case, func, select

from app.matching import LIKELY, Details, find_lookalikes
from app.models import Appearance, Event, NotDuplicate, Player

# Any fixed number works. Everyone adding a player waits for the same lock.
ADDING_A_PLAYER = 7_201


class PossibleDuplicate(Exception):
    """The new player is likely someone who is already there."""

    def __init__(self, lookalikes):
        super().__init__("This player looks like someone who is already in the system")
        self.lookalikes = lookalikes


@dataclass
class Totals:
    matches: int = 0
    minutes: int = 0
    goals: int = 0
    assists: int = 0
    shots: int = 0
    yellow_cards: int = 0
    red_cards: int = 0


def add_player(session, details, different_from, user):
    """Add a player, unless they are likely already there.

    different_from maps the ID of each lookalike the user says is a different person to their reason.
    """
    # One at a time, so when two people add the same player together, the second one is still warned
    session.execute(select(func.pg_advisory_xact_lock(ADDING_A_PLAYER)))

    # Look again instead of trusting an earlier check, because somebody may have been added since
    lookalikes = find_lookalikes(session, details)
    if any(item.comparison.level == LIKELY and item.player.id not in different_from for item in lookalikes):
        raise PossibleDuplicate(lookalikes)

    player = Player(
        name=details.name, date_of_birth=details.date_of_birth, team_id=details.team_id,
        position=details.position, shirt_number=details.shirt_number,
    )
    session.add(player)
    session.flush()
    for item in lookalikes:
        if item.player.id in different_from:
            # The new player always has the higher ID
            session.add(NotDuplicate(
                first_player_id=item.player.id, second_player_id=player.id, reason=different_from[item.player.id], decided_by=user,
            ))
    session.flush()
    return player


def current_player(session, player_id):
    """The player with this ID. If the record was merged, the one it was merged into."""
    player = session.get(Player, player_id)
    while player and player.merged_into_id:
        player = session.get(Player, player.merged_into_id)
    return player


def record_event(session, match_id, player_id, kind, minute):
    """Save a live event. If the player's record was merged, even a moment ago, it goes to the kept one."""
    while True:
        # Waits for a merge of this player to finish, and stops a new one from starting before this is saved
        player = session.scalar(select(Player).where(Player.id == player_id).with_for_update(read=True).execution_options(populate_existing=True))
        if player is None:
            return None
        if player.merged_into_id is None:
            break
        player_id = player.merged_into_id
    if session.scalar(select(Appearance.id).where(Appearance.match_id == match_id, Appearance.player_id == player_id)) is None:
        return None
    event = Event(match_id=match_id, player_id=player_id, kind=kind, minute=minute)
    session.add(event)
    session.flush()
    return event


def totals_for(session, player_ids):
    """Totals for each player, counted from their matches and events."""
    totals = {player_id: Totals() for player_id in player_ids}
    played = select(Appearance.player_id, func.count(), func.sum(Appearance.minutes)).where(Appearance.player_id.in_(totals)).group_by(Appearance.player_id)
    for player_id, matches, minutes in session.execute(played):
        totals[player_id].matches, totals[player_id].minutes = matches, minutes

    def count(*kinds):
        return func.count(case((Event.kind.in_(kinds), 1)))

    # A goal is also a shot
    counts = select(
        Event.player_id, count("goal"), count("assist"), count("shot", "goal"), count("yellow_card"), count("red_card"),
    ).where(Event.player_id.in_(totals)).group_by(Event.player_id)
    for player_id, goals, assists, shots, yellow, red in session.execute(counts):
        row = totals[player_id]
        row.goals, row.assists, row.shots, row.yellow_cards, row.red_cards = goals, assists, shots, yellow, red
    return totals


def details_from(data):
    return Details(data.name, data.date_of_birth, data.team_id, data.position, data.shirt_number)
