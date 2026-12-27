from datetime import date, datetime, timezone

import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.database import alembic_config
from app.models import Appearance, Event, Match, Merge, NotDuplicate, Player, Team


@pytest.fixture
def match(session):
    home, away = Team(name="Home FC"), Team(name="Away FC")
    session.add_all([home, away])
    session.flush()
    match = Match(played_on=date(2026, 3, 1), home_team_id=home.id, away_team_id=away.id)
    session.add(match)
    session.flush()
    return match


@pytest.fixture
def players(session):
    players = [Player(name="Brian Otieno"), Player(name="Bryan Otieno"), Player(name="Kevin Otieno")]
    session.add_all(players)
    session.flush()
    return players


def assert_refused(session, rule, *rows):
    """The database itself refuses the rows because of the named rule."""
    with pytest.raises(IntegrityError, match=rule), session.begin_nested():
        session.add_all(rows)
        session.flush()
        session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))


def test_migrations_match_the_models(engine):
    command.check(alembic_config())


def test_simple_names_follow_the_name(session, players):
    players[0].name = "Bryan Ng'ang'a"
    session.flush()
    assert players[0].search_name == "bryan nganga"
    assert players[0].match_name == "brian nganga"


def test_a_player_appears_once_in_a_match(session, match, players):
    rows = [Appearance(match_id=match.id, player_id=players[0].id, team_id=match.home_team_id, minutes=45) for _ in range(2)]
    assert_refused(session, "uq_appearances_match_player", *rows)


def test_an_event_needs_an_appearance(session, match, players):
    assert_refused(session, "fk_events_appearance", Event(match_id=match.id, player_id=players[0].id, kind="goal", minute=10))


def test_an_appearance_and_its_events_can_move_in_any_order(session, match, players):
    appearance = Appearance(match_id=match.id, player_id=players[0].id, team_id=match.home_team_id, minutes=90)
    session.add(appearance)
    session.flush()
    event = Event(match_id=match.id, player_id=players[0].id, kind="goal", minute=10)
    session.add(event)
    session.flush()

    appearance.player_id = players[1].id
    session.flush()
    event.player_id = players[1].id
    session.flush()
    session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))


def test_unknown_event_kind_is_refused(session, match, players):
    session.add(Appearance(match_id=match.id, player_id=players[0].id, team_id=match.home_team_id, minutes=90))
    session.flush()
    assert_refused(session, "ck_events_kind", Event(match_id=match.id, player_id=players[0].id, kind="dance", minute=10))


def test_a_player_cannot_be_merged_into_themselves(session, players):
    with pytest.raises(IntegrityError, match="ck_players_not_merged_into_self"), session.begin_nested():
        players[0].merged_into_id = players[0].id
        session.flush()


def test_a_record_is_in_one_active_merge_at_a_time(session, players):
    first, second, third = (player.id for player in players)
    merge = Merge(kept_player_id=first, merged_player_id=second, merged_by="Amina")
    session.add(merge)
    session.flush()
    assert_refused(session, "uq_merges_active", Merge(kept_player_id=third, merged_player_id=second, merged_by="Peter"))

    # Once the first merge is undone, the record can be merged again
    merge.undone_at = datetime.now(timezone.utc)
    session.flush()
    session.add(Merge(kept_player_id=third, merged_player_id=second, merged_by="Peter"))
    session.flush()


def test_a_different_people_pair_is_stored_one_way_round(session, players):
    first, second = players[0].id, players[1].id
    assert_refused(session, "ck_not_duplicates_order", NotDuplicate(first_player_id=second, second_player_id=first, reason="Brothers", decided_by="Amina"))
