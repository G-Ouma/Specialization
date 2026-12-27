from collections import Counter, defaultdict

import pytest
from sqlalchemy import func, select, text

from app.models import Appearance, Event, Match, Player, Team
from app.sample_data import DUPLICATES, NAMESAKES, TEAMS, clear, make_dataset, save
from app.text import search_key


@pytest.fixture(scope="module", params=range(1, 21))
def data(request):
    return make_dataset(request.param)


def test_the_same_seed_makes_the_same_data():
    assert make_dataset(5) == make_dataset(5)
    assert make_dataset(5) != make_dataset(6)


def test_every_club_plays_every_other_home_and_away(data):
    assert Counter((home, away) for _, home, away in data.matches) == Counter((h, a) for h in TEAMS for a in TEAMS if h != a)
    # And nobody plays twice on one day
    days = Counter((day, team) for day, home, away in data.matches for team in (home, away))
    assert set(days.values()) == {1}


def test_each_side_plays_eleven_full_matches_worth_of_minutes(data):
    minutes = defaultdict(int)
    for row in data.appearances:
        minutes[row.match, row.team] += row.minutes
    assert set(minutes.values()) == {11 * 90}


def test_events_belong_to_players_in_that_match(data):
    played = {(row.match, row.player) for row in data.appearances}
    assert len(played) == len(data.appearances)
    assert all((event.match, event.player) in played for event in data.events)


def test_duplicates_look_different_but_share_a_career(data):
    assert len(data.duplicates) == DUPLICATES
    matches = defaultdict(set)
    for row in data.appearances:
        matches[row.player].add(row.match)
    shared = 0
    for pair in data.duplicates:
        original, copy = data.players[pair.original], data.players[pair.copy]
        assert original.name != copy.name
        assert original.team == copy.team
        assert matches[pair.original] and matches[pair.copy]
        shared += len(matches[pair.original] & matches[pair.copy])
    # Every fourth duplicate was added in the middle of a match
    assert shared == DUPLICATES // 4


def test_only_planned_players_share_a_name(data):
    assert len(data.namesakes) == NAMESAKES
    for first, second in data.namesakes:
        assert data.players[first].name == data.players[second].name
        assert data.players[first].team != data.players[second].team
    originals = data.players[:len(data.players) - DUPLICATES]
    assert len({search_key(player.name) for player in originals}) == len(originals) - NAMESAKES


def test_saving_keeps_everything(session):
    data = make_dataset()
    ids = save(session, data)
    session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))

    def count(table):
        return session.scalar(select(func.count()).select_from(table))

    assert (count(Player), count(Match)) == (len(data.players), len(data.matches))
    assert (count(Appearance), count(Event)) == (len(data.appearances), len(data.events))
    pair = data.duplicates[0]
    assert session.get(Player, ids[pair.copy]).name == data.players[pair.copy].name

    clear(session)
    assert count(Player) == count(Team) == count(Event) == 0
