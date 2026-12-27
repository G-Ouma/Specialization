from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.main import app
from app.models import Appearance, Event, Match, NotDuplicate, Player, Team
from app.sample_data import clear

BRIAN = {"name": "Brian Otieno", "date_of_birth": "2001-04-10", "position": "Forward", "shirt_number": 9}


@pytest.fixture
def database(engine):
    """The API saves for real, so clear up after each test."""
    yield engine
    with Session(engine) as session, session.begin():
        clear(session)


@pytest.fixture
def client(database):
    with TestClient(app) as client:
        yield client


@pytest.fixture
def clubs(database):
    with Session(database) as session, session.begin():
        clubs = [Team(name="Home FC"), Team(name="Away FC")]
        session.add_all(clubs)
        session.flush()
        return [club.id for club in clubs]


def add(client, different_from=(), **details):
    return client.post("/players", json={**BRIAN, "user": "Amina", "different_from": list(different_from), **details})


def count(database, table):
    with Session(database) as session:
        return session.scalar(select(func.count()).select_from(table))


def test_a_new_player_is_added(client, clubs):
    reply = add(client, team_id=clubs[0], name="  Brian   Otieno ")
    assert reply.status_code == 201
    player = reply.json()
    assert (player["name"], player["team"], player["date_of_birth"]) == ("Brian Otieno", "Home FC", "2001-04-10")
    assert client.get(f"/players/{player['id']}").json() == player


def test_checking_shows_lookalikes_and_saves_nothing(client, database):
    existing = add(client).json()
    reply = client.post("/players/check", json={"name": "Otieno Bryan", "date_of_birth": "2001-04-10"})
    assert reply.json() == {"lookalikes": [{
        "player": existing, "level": "likely the same",
        "reasons": ["names in a different order, name spelled differently", "same date of birth"],
    }]}
    assert count(database, Player) == 1


def test_a_likely_duplicate_is_not_saved(client, database):
    existing = add(client).json()
    reply = add(client, name="Bryan Otieno")
    assert reply.status_code == 409
    assert "already in the system" in reply.json()["detail"]
    assert reply.json()["lookalikes"][0]["player"] == existing
    assert count(database, Player) == 1


def test_a_different_person_is_saved_with_the_reason(client, database):
    existing = add(client).json()
    reply = add(client, name="Bryan Otieno", different_from=[{"player_id": existing["id"], "reason": "Cousins"}])
    assert reply.status_code == 201
    with Session(database) as session:
        pair = session.scalars(select(NotDuplicate)).one()
        assert (pair.first_player_id, pair.second_player_id) == (existing["id"], reply.json()["id"])
        assert (pair.reason, pair.decided_by) == ("Cousins", "Amina")


def test_every_likely_match_needs_an_answer(client):
    first = add(client).json()
    second = add(client, name="Bryan Otieno", different_from=[{"player_id": first["id"], "reason": "Cousins"}]).json()
    reply = add(client, name="Otieno Brian", different_from=[{"player_id": first["id"], "reason": "Not him"}])
    assert reply.status_code == 409
    assert {item["player"]["id"] for item in reply.json()["lookalikes"]} == {first["id"], second["id"]}


def test_a_possible_match_does_not_stop_the_user(client):
    add(client)
    details = {"name": "Brian Otieno"}
    assert client.post("/players/check", json=details).json()["lookalikes"][0]["level"] == "possibly the same"
    assert client.post("/players", json={**details, "user": "Amina"}).status_code == 201


def test_two_people_adding_the_same_player_at_once(client, database):
    ready = Barrier(4)

    def press_add(name):
        ready.wait()
        return add(client, name=name).status_code

    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(press_add, ["Brian Otieno", "Bryan Otieno", "Otieno Brian", "Brian Otieno"]))
    assert sorted(codes) == [201, 409, 409, 409]
    assert count(database, Player) == 1


@pytest.mark.parametrize("wrong", [
    {"name": " "}, {"name": "12345"}, {"name": "B" * 101}, {"date_of_birth": "2999-01-01"}, {"date_of_birth": "1900-01-01"},
    {"shirt_number": 0}, {"shirt_number": 100}, {"position": "Coach"}, {"team_id": 999_999}, {"user": "Somebody"},
    {"different_from": [{"player_id": 1, "reason": "  "}]},
])
def test_wrong_details_are_refused(client, database, wrong):
    assert client.post("/players", json={**BRIAN, "user": "Amina", **wrong}).status_code == 422
    assert count(database, Player) == 0


def test_totals_are_counted_and_a_merged_id_leads_to_the_kept_record(client, database, clubs):
    kept = add(client).json()["id"]
    merged = client.post("/players", json={"name": "Peter Okoth", "user": "Amina"}).json()["id"]
    with Session(database) as session, session.begin():
        for minutes in (90, 60):
            match = Match(played_on=date(2026, 3, 1), home_team_id=clubs[0], away_team_id=clubs[1])
            session.add(match)
            session.flush()
            session.add(Appearance(match_id=match.id, player_id=kept, team_id=clubs[0], minutes=minutes))
            session.flush()
            session.add_all(Event(match_id=match.id, player_id=kept, kind=kind, minute=10) for kind in ("goal", "shot", "yellow_card"))
        session.get(Player, merged).merged_into_id = kept

    player = client.get(f"/players/{merged}").json()
    assert player["id"] == kept
    assert player["totals"] == {"matches": 2, "minutes": 150, "goals": 2, "assists": 0, "shots": 4, "yellow_cards": 2, "red_cards": 0}


def test_an_unknown_player(client):
    assert client.get("/players/999999").status_code == 404


def test_the_page_and_its_lists(client, clubs):
    assert "Add a player" in client.get("/").text
    options = client.get("/options").json()
    assert [team["name"] for team in options["teams"]] == ["Away FC", "Home FC"]
    assert options["positions"] == ["Goalkeeper", "Defender", "Midfielder", "Forward"]
