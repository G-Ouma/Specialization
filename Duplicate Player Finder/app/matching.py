"""Spots players who look like the same person. It only suggests: a person always decides.

It works in two steps. PostgreSQL first finds everyone with a roughly similar name or the same date of
birth. Then each detail adds or removes points, and every reason is kept so it can be shown.
"""

from dataclasses import dataclass, field
from datetime import date
from itertools import batched

from sqlalchemy import and_, exists, func, or_, select, tuple_
from sqlalchemy.orm import aliased

from app.models import Appearance, NotDuplicate, Player
from app.text import match_key, search_key

# How similar two names must be for a closer look: 1 is identical, 0 has nothing in common
NAME_SIMILARITY = 0.3

LIKELY = "likely the same"
POSSIBLE = "possibly the same"
LIKELY_POINTS = 70
POSSIBLE_POINTS = 45

FULL_MATCH = 90


@dataclass
class Details:
    """What is known about a player. Anything except the name can be missing."""
    name: str
    date_of_birth: date | None = None
    team_id: int | None = None
    position: str | None = None
    shirt_number: int | None = None

    @classmethod
    def of(cls, player):
        return cls(player.name, player.date_of_birth, player.team_id, player.position, player.shirt_number)


@dataclass
class SharedMatches:
    """The matches in which both records appear."""
    count: int = 0
    on_opposing_teams: bool = False
    # Together they played longer than the match, so they can't be one player entered twice
    too_many_minutes: bool = False


@dataclass
class Comparison:
    points: int = 0
    reasons: list[str] = field(default_factory=list)
    ruled_out: bool = False

    def add(self, points, reason):
        self.points += points
        self.reasons.append(reason)

    @property
    def level(self):
        if self.ruled_out or self.points < POSSIBLE_POINTS:
            return None
        return LIKELY if self.points >= LIKELY_POINTS else POSSIBLE


def compare(first, second, shared=None):
    """Weigh up two players' details."""
    result = Comparison()
    compare_names(result, first.name, second.name)
    compare_birthdays(result, first.date_of_birth, second.date_of_birth)
    if first.team_id and second.team_id:
        if first.team_id == second.team_id:
            result.add(15, "same club")
        else:
            result.add(0, "different clubs, which could be a transfer")
    if first.position and first.position == second.position:
        result.add(5, "same position")
    if first.shirt_number and first.shirt_number == second.shirt_number:
        result.add(5, "same shirt number")
    if shared and shared.count:
        compare_shared_matches(result, shared)
    return result


def compare_names(result, first, second):
    first_words, second_words = search_key(first).split(), search_key(second).split()
    if first_words == second_words:
        # A single name, such as a nickname, is shared by more people than a full one
        result.add(50 if len(first_words) > 1 else 30, "same name")
        return
    pairs = pair_words(first_words, second_words)
    unpaired = min(len(first_words), len(second_words)) - len(pairs)
    kinds = [kind for _, _, kind in pairs]
    full_names = sum(kind != "initial" for kind in kinds)

    if not full_names:
        # Not enough on its own to rule them out: it could be a nickname. The other details must make up for it
        result.add(-10, "different names")
        return
    if unpaired or len(pairs) < 2:
        if full_names >= 2:
            result.add(15, "names partly the same")
        else:
            result.add(-10, "only one name in common")
        return

    points, reasons = 50, []
    if [j for _, j, _ in sorted(pairs)] != sorted(j for _, j, _ in pairs):
        points -= 5
        reasons.append("names in a different order")
    if "initial" in kinds:
        points -= 15
        reasons.append("an initial in place of a name")
    if "spelling" in kinds or "typing" in kinds:
        points -= 5
        reasons.append("name spelled differently")
    if len(first_words) != len(second_words):
        points -= 15
        reasons.append("one name is longer")
    result.add(points, ", ".join(reasons))


def pair_words(first, second):
    """Pair up the words of two names, best matches first. Returns (position, position, kind) for each."""
    pairs, left, right = [], set(range(len(first))), set(range(len(second)))
    for wanted in ("same", "spelling", "typing", "initial"):
        for i in sorted(left):
            for j in sorted(right):
                if word_match(first[i], second[j]) == wanted:
                    pairs.append((i, j, wanted))
                    left.remove(i)
                    right.remove(j)
                    break
    return pairs


def word_match(first, second):
    """How two words match: same, spelling, typing, initial or None."""
    if first == second:
        return "same"
    if match_key(first) == match_key(second):
        return "spelling"
    if 1 in (len(first), len(second)):
        return "initial" if first[:1] == second[:1] else None
    # The first letter must agree: Achieng and Ochieng, or Atieno and Otieno, are different names
    if first[0] == second[0] and min(len(first), len(second)) >= 4 and one_slip_apart(first, second):
        return "typing"
    return None


def one_slip_apart(first, second):
    """True if one letter was added, left out, changed, or swapped with its neighbour."""
    if len(first) > len(second):
        first, second = second, first
    if len(second) - len(first) > 1 or first == second:
        return False
    start = next((i for i, (a, b) in enumerate(zip(first, second)) if a != b), len(first))
    if len(first) != len(second):
        return first[start:] == second[start + 1:]
    changed = first[start + 1:] == second[start + 1:]
    swapped = first[start:start + 2] == second[start:start + 2][::-1] and first[start + 2:] == second[start + 2:]
    return changed or swapped


def compare_birthdays(result, first, second):
    if not first or not second:
        return
    if first == second:
        result.add(40, "same date of birth")
    elif (first.year, first.month, first.day) == (second.year, second.day, second.month):
        result.add(20, "day and month of birth swapped")
    elif sum(a != b for a, b in zip(first.isoformat(), second.isoformat())) == 1:
        result.add(15, "date of birth differs by one digit")
    else:
        result.add(-50, "different dates of birth")


def compare_shared_matches(result, shared):
    if shared.on_opposing_teams:
        result.ruled_out = True
        result.add(0, "played against each other")
    elif shared.too_many_minutes:
        result.add(-40, "both played in the same match, for longer than one player could")
    else:
        result.add(-10, "both appear in the same match, so check it was one person")


@dataclass
class Lookalike:
    player: Player
    comparison: Comparison


@dataclass
class SuspectedPair:
    first: Player
    second: Player
    comparison: Comparison


def find_lookalikes(session, details):
    """Existing players who look like the one being added, strongest first."""
    set_similarity(session)
    similar = [Player.match_name.bool_op("%")(match_key(details.name))]
    if details.date_of_birth:
        similar.append(Player.date_of_birth == details.date_of_birth)
    candidates = session.scalars(select(Player).where(Player.merged_into_id.is_(None), or_(*similar)))
    found = [Lookalike(player, compare(details, Details.of(player))) for player in candidates]
    found = [item for item in found if item.comparison.level]
    return sorted(found, key=lambda item: (-item.comparison.points, item.player.id))


def find_suspected_pairs(session):
    """Players already in the database who look like the same person, strongest first."""
    set_similarity(session)
    first, second = aliased(Player), aliased(Player)
    decided = exists().where(NotDuplicate.first_player_id == first.id, NotDuplicate.second_player_id == second.id)

    def pairs_where(rule):
        return select(first.id, second.id).join(second, and_(first.id < second.id, rule)).where(
            first.merged_into_id.is_(None), second.merged_into_id.is_(None), ~decided
        )

    # Two searches joined together, because PostgreSQL can use an index for each one
    names, birthdays = first.match_name.bool_op("%")(second.match_name), first.date_of_birth == second.date_of_birth
    candidates = [tuple(row) for row in session.execute(pairs_where(names).union(pairs_where(birthdays)))]
    ids = {player_id for pair in candidates for player_id in pair}
    players = {}
    for batch in batched(ids, 5000):
        players.update((player.id, player) for player in session.scalars(select(Player).where(Player.id.in_(batch))))
    # Shared matches can only lower the points, so look them up just for the pairs that matter
    pairs = [pair for pair in candidates if compare(Details.of(players[pair[0]]), Details.of(players[pair[1]])).level]
    shared = shared_matches(session, pairs)

    found = []
    for pair in pairs:
        one, two = players[pair[0]], players[pair[1]]
        comparison = compare(Details.of(one), Details.of(two), shared.get(pair))
        if comparison.level:
            found.append(SuspectedPair(one, two, comparison))
    return sorted(found, key=lambda item: (-item.comparison.points, item.first.id, item.second.id))


def set_similarity(session):
    """Set how similar names must be for the % search, for this transaction only."""
    session.execute(select(func.set_config("pg_trgm.similarity_threshold", str(NAME_SIMILARITY), True)))


def shared_matches(session, pairs):
    """For each pair of player IDs, lower ID first, the matches in which both appear."""
    one, two = aliased(Appearance), aliased(Appearance)
    # A match with extra time is longer, so use the longest appearance in it
    lengths = select(Appearance.match_id, func.max(Appearance.minutes).label("longest")).group_by(Appearance.match_id).subquery()
    length = func.greatest(lengths.c.longest, FULL_MATCH)
    shared = {}
    for batch in batched(pairs, 5000):
        rows = session.execute(
            select(
                one.player_id, two.player_id, func.count(),
                func.bool_or(one.team_id != two.team_id), func.bool_or(one.minutes + two.minutes > length),
            )
            .join(two, one.match_id == two.match_id)
            .join(lengths, lengths.c.match_id == one.match_id)
            .where(tuple_(one.player_id, two.player_id).in_(batch))
            .group_by(one.player_id, two.player_id)
        )
        shared.update(((a, b), SharedMatches(count, opposing, too_many)) for a, b, count, opposing, too_many in rows)
    return shared
