from datetime import date

import pytest

from app.matching import LIKELY, POSSIBLE, Details, SharedMatches, compare, find_lookalikes, find_suspected_pairs, one_slip_apart
from app.models import Appearance, Match, NotDuplicate, Player, Team

BORN = date(2001, 4, 10)


def details(name="Brian Otieno", born=BORN, team=1, position="Forward", shirt=9):
    return Details(name, born, team, position, shirt)


# Names

@pytest.mark.parametrize("other, reason", [
    ("Brian Otieno", "same name"),
    ("BRIAN  OTIENO", "same name"),
    ("Otieno Brian", "different order"),
    ("Bryan Otieno", "spelled differently"),
    ("Brain Otieno", "spelled differently"),
    ("Brian Otiemo", "spelled differently"),
    ("Brian Ochieng Otieno", "one name is longer"),
    ("B. Otieno", "initial"),
])
def test_same_person_typed_another_way(other, reason):
    result = compare(details(), details(other))
    assert result.level == LIKELY
    assert reason in result.reasons[0]


@pytest.mark.parametrize("first, second", [
    ("Brian Otieno", "Kevin Otieno"),
    ("Brian Otieno", "Brian Odhiambo"),
    # One letter apart, but different names
    ("Brian Achieng", "Brian Ochieng"),
    ("Brian Atieno", "Brian Otieno"),
    ("K. Otieno", "Brian Otieno"),
    ("B. O.", "Brian Otieno"),
])
def test_different_names_are_not_flagged(first, second):
    # Even at the same club, when a date of birth is missing
    assert compare(details(first), details(second, born=None)).level is None


@pytest.mark.parametrize("first, second, expected", [
    ("otieno", "otieno", False), ("otieno", "oteino", True), ("otieno", "otien", True), ("otieno", "ottieno", True),
    ("otieno", "otiemo", True), ("otieno", "oteina", False), ("otieno", "ot", False),
])
def test_one_slip_apart(first, second, expected):
    assert one_slip_apart(first, second) == one_slip_apart(second, first) == expected


# Other details

def test_namesakes_with_different_birthdays_are_not_flagged():
    assert compare(details(), details(born=date(1996, 11, 23))).level is None


def test_a_birthday_typing_mistake_still_counts():
    assert compare(details(), details(born=date(2001, 10, 4))).level == LIKELY
    assert compare(details(), details(born=date(2001, 4, 11))).level == LIKELY


def test_a_transfer_does_not_hide_a_duplicate():
    assert compare(details(), details("Otieno Brian", team=2, shirt=None)).level == LIKELY


def test_missing_details_neither_help_nor_hurt():
    result = compare(details(), Details("Brian Otieno"))
    assert result.reasons == ["same name"]
    assert result.level == POSSIBLE


def test_a_different_name_is_never_more_than_possible():
    # A nickname, or twins at the same club
    assert compare(details(), details("Kevo")).level == POSSIBLE


def test_the_order_of_the_two_players_does_not_matter():
    first, second = details("Brian Ochieng Otieno"), details("Otieno Bryan", born=None)
    assert compare(first, second) == compare(second, first)


# Matches in which both appear

def test_opponents_are_ruled_out():
    assert compare(details(), details(), SharedMatches(1, on_opposing_teams=True)).level is None


def test_a_split_match_still_looks_like_one_player():
    result = compare(details(), details(), SharedMatches(1))
    assert result.level == LIKELY
    assert "same match" in result.reasons[-1]


def test_too_many_minutes_weakens_the_case():
    assert compare(details(), details(shirt=None), SharedMatches(1, too_many_minutes=True)).level == LIKELY
    assert compare(details(), details(born=None), SharedMatches(1, too_many_minutes=True)).level is None


# Searching the database

@pytest.fixture
def clubs(session):
    clubs = [Team(name="Home FC"), Team(name="Away FC")]
    session.add_all(clubs)
    session.flush()
    return clubs


def add_player(session, name, club=None, born=BORN, **values):
    player = Player(name=name, team_id=club and club.id, date_of_birth=born, **values)
    session.add(player)
    session.flush()
    return player


def play(session, clubs, *appearances):
    """One match, with (player, club, minutes) for each player in it."""
    match = Match(played_on=date(2026, 3, 1), home_team_id=clubs[0].id, away_team_id=clubs[1].id)
    session.add(match)
    session.flush()
    session.add_all(Appearance(match_id=match.id, player_id=player.id, team_id=club.id, minutes=minutes) for player, club, minutes in appearances)
    session.flush()


def names(found):
    return [item.player.name for item in found]


def test_lookalikes_come_strongest_first(session, clubs):
    add_player(session, "Kevin Otieno", born=date(1995, 1, 1))
    add_player(session, "B. Otieno", clubs[0], born=None)
    add_player(session, "Brian Otieno", clubs[0])
    found = find_lookalikes(session, Details("Otieno Bryan", BORN, clubs[0].id))
    assert names(found) == ["Brian Otieno", "B. Otieno"]


def test_other_spellings_and_nicknames_are_found(session, clubs):
    add_player(session, "Mohamed Ali", clubs[0], position="Forward")
    assert names(find_lookalikes(session, Details("Muhammad Aly"))) == ["Mohamed Ali"]
    assert names(find_lookalikes(session, Details("Medi", BORN, clubs[0].id, "Forward"))) == ["Mohamed Ali"]


def test_merged_players_are_left_out(session):
    kept, merged = add_player(session, "Brian Otieno"), add_player(session, "Bryan Otieno")
    assert len(find_suspected_pairs(session)) == 1
    merged.merged_into_id = kept.id
    session.flush()
    assert find_suspected_pairs(session) == []
    assert names(find_lookalikes(session, Details("Bryan Otieno", BORN))) == ["Brian Otieno"]


def test_a_pair_marked_as_different_people_is_not_flagged_again(session):
    first, second = add_player(session, "Brian Otieno"), add_player(session, "Bryan Otieno")
    session.add(NotDuplicate(first_player_id=first.id, second_player_id=second.id, reason="Brothers", decided_by="Amina"))
    session.flush()
    assert find_suspected_pairs(session) == []


def test_shared_matches_are_checked(session, clubs):
    home, away = clubs
    first, second = add_player(session, "Brian Otieno", home), add_player(session, "Bryan Otieno", home)
    play(session, clubs, (first, home, 50), (second, home, 40))
    assert "check it was one person" in find_suspected_pairs(session)[0].comparison.reasons[-1]

    # 30 minutes too many
    play(session, clubs, (first, home, 60), (second, home, 60))
    assert "longer than one player could" in find_suspected_pairs(session)[0].comparison.reasons[-1]

    play(session, clubs, (first, home, 90), (second, away, 90))
    assert find_suspected_pairs(session) == []


def test_extra_time_allows_more_minutes(session, clubs):
    home = clubs[0]
    first, second, keeper = (add_player(session, name, home, born=born) for name, born in [("Brian Otieno", BORN), ("Bryan Otieno", BORN), ("Peter Okoth", None)])
    play(session, clubs, (first, home, 70), (second, home, 50), (keeper, home, 120))
    assert "check it was one person" in find_suspected_pairs(session)[0].comparison.reasons[-1]
