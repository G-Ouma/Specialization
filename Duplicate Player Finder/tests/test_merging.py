import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import astuple
from datetime import date
from threading import Barrier

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import merging
from app.matching import find_suspected_pairs
from app.merging import MergeRefused, merge_players, preview_merge
from app.models import Appearance, Event, Match, Merge, MergeChange, NotDuplicate, Player, Team
from app.players import Totals, record_event, totals_for
from app.sample_data import make_dataset, save
from app.schemas import REVIEWERS

REVIEWER = REVIEWERS[0]


class Season:
    """Two clubs, and two records of Brian Otieno who played one match each."""

    def __init__(self, session):
        self.session = session
        self.home, self.away = Team(name="Home FC"), Team(name="Away FC")
        session.add_all([self.home, self.away])
        session.flush()
        self.kept = self.player("Brian Otieno", date_of_birth=date(2001, 4, 10), team_id=self.home.id)
        self.merged = self.player("Bryan Otieno", position="Forward", team_id=self.home.id)
        self.first, self.second = self.match(1), self.match(8)
        self.play(self.first, self.kept, 90, "goal", "shot")
        self.play(self.second, self.merged, 70, "goal", "assist", "yellow_card")

    def player(self, name, **details):
        player = Player(name=name, **details)
        self.session.add(player)
        self.session.flush()
        return player.id

    def match(self, day):
        match = Match(played_on=date(2026, 3, day), home_team_id=self.home.id, away_team_id=self.away.id)
        self.session.add(match)
        self.session.flush()
        return match.id

    def play(self, match, player, minutes, *events, team=None):
        self.session.add(Appearance(match_id=match, player_id=player, team_id=(team or self.home).id, minutes=minutes))
        self.session.flush()
        self.session.add_all(Event(match_id=match, player_id=player, kind=kind, minute=10) for kind in events)
        self.session.flush()

    def totals(self, player):
        return totals_for(self.session, [player])[player]


@pytest.fixture
def season(session):
    return Season(session)


@pytest.fixture
def saved(database):
    """The same season, really saved, for tests that need more than one transaction."""
    with Session(database, expire_on_commit=False) as session, session.begin():
        return Season(session)


def snapshot(session):
    """Every row of every table that a merge could change."""
    tables = (Player, Appearance, Event, Merge, MergeChange)
    return {table.__tablename__: sorted(tuple(row) for row in session.execute(select(table.__table__))) for table in tables}


# An ordinary merge

def test_everything_moves_to_the_kept_record(session, season):
    merge_players(session, season.kept, season.merged, REVIEWER)
    assert season.totals(season.kept) == Totals(matches=2, minutes=160, goals=2, assists=1, shots=3, yellow_cards=1)
    assert season.totals(season.merged) == Totals()
    assert session.get(Player, season.merged).merged_into_id == season.kept
    assert session.scalar(select(func.count()).select_from(Player)) == 2


def test_the_preview_changes_nothing(session, season):
    before = snapshot(session)
    preview = preview_merge(session, season.kept, season.merged)
    assert snapshot(session) == before
    assert preview.suggested_details == ["position"]
    assert preview.shared == []


def test_details_are_copied_only_when_asked(session, season):
    merge_players(session, season.kept, season.merged, REVIEWER, take_from_merged=["name", "position"])
    kept = session.get(Player, season.kept)
    assert (kept.name, kept.search_name, kept.position, kept.date_of_birth) == ("Bryan Otieno", "bryan otieno", "Forward", date(2001, 4, 10))


def test_every_changed_row_is_logged(session, season):
    # With a match in both records, so that one appearance changes and one is removed
    season.play(season.first, season.merged, 30, "shot")
    before = snapshot(session)
    merge = merge_players(session, season.kept, season.merged, REVIEWER, ["name"], {season.first: 85}, reason="Same date of birth on his licence")
    assert (merge.merged_by, merge.reason) == (REVIEWER, "Same date of birth on his licence")
    after = snapshot(session)

    changed = {(table, row[0]) for table in ("players", "appearances", "events") for row in set(before[table]) ^ set(after[table])}
    logged = {(change.table_name, change.row_id): change for change in session.scalars(select(MergeChange))}
    assert set(logged) == changed
    assert logged["players", season.kept].before == {"name": "Brian Otieno"}
    assert logged["players", season.kept].after == {"name": "Bryan Otieno"}
    removed = [change for change in logged.values() if change.after is None]
    assert [change.before for change in removed] == [{"match_id": season.first, "player_id": season.merged, "team_id": season.home.id, "minutes": 30}]


def test_merging_every_duplicate_in_the_made_up_season(session):
    data = make_dataset()
    ids = save(session, data)
    everyone = totals_for(session, ids)

    for pair in data.duplicates:
        kept, merged = ids[pair.original], ids[pair.copy]
        shared = preview_merge(session, kept, merged).shared
        merge_players(session, kept, merged, REVIEWER, minutes={match.match_id: match.suggested_minutes for match in shared})
        one, two, both = everyone[kept], everyone[merged], totals_for(session, [kept])[kept]
        # The split match counts once, and its two parts add up to the whole
        assert both.matches == one.matches + two.matches - len(shared)
        assert astuple(both)[1:] == tuple(a + b for a, b in zip(astuple(one)[1:], astuple(two)[1:]))
    assert find_suspected_pairs(session) == []


# Both records in the same match

def test_the_right_minutes_are_needed_for_a_shared_match(session, season):
    season.play(season.first, season.merged, 30, "shot")
    match = preview_merge(session, season.kept, season.merged).shared[0]
    # 90 and 30 don't fit in one match, so the longer one is suggested
    assert (match.kept_minutes, match.merged_minutes, match.length, match.suggested_minutes) == (90, 30, 90, 90)
    for minutes in ({}, {season.first: 91}, {season.first: -1}, {season.first: 90, season.second: 70}):
        with pytest.raises(MergeRefused):
            merge_players(session, season.kept, season.merged, REVIEWER, minutes=minutes)

    merge_players(session, season.kept, season.merged, REVIEWER, minutes={season.first: 85})
    assert season.totals(season.kept) == Totals(matches=2, minutes=155, goals=2, assists=1, shots=4, yellow_cards=1)


def test_two_halves_of_a_match_are_added_together(session, season):
    third = season.match(15)
    season.play(third, season.kept, 40)
    season.play(third, season.merged, 50)
    assert preview_merge(session, season.kept, season.merged).shared[0].suggested_minutes == 90


def test_opponents_cannot_be_merged(session, season):
    season.play(season.first, season.merged, 90, team=season.away)
    with pytest.raises(MergeRefused, match="against each other"):
        merge_players(session, season.kept, season.merged, REVIEWER, minutes={season.first: 90})


# Records that were already decided about

def test_a_merged_record_cannot_be_merged_again(session, season):
    other = season.player("B. Otieno")
    merge_players(session, season.kept, season.merged, REVIEWER)
    for kept, merged in [(other, season.merged), (season.merged, other), (season.kept, season.kept)]:
        with pytest.raises(MergeRefused):
            merge_players(session, kept, merged, REVIEWER)


def test_a_kept_record_can_be_merged_again(session, season):
    other = season.player("B. Otieno")
    merge_players(session, season.kept, season.merged, REVIEWER)
    merge_players(session, other, season.kept, REVIEWER)
    assert season.totals(other).matches == 2


def test_the_preview_warns_when_somebody_said_they_are_different(session, season):
    session.add(NotDuplicate(first_player_id=season.kept, second_player_id=season.merged, reason="Cousins", decided_by="Amina"))
    session.flush()
    assert "Cousins" in preview_merge(session, season.kept, season.merged).warnings[0]


# All or nothing, and people acting at the same time

def test_a_failure_halfway_changes_nothing(database, saved, monkeypatch):
    with Session(database) as session:
        before = snapshot(session)

    def fail(*args):
        raise RuntimeError("Something broke")

    monkeypatch.setattr(merging, "check_nothing_lost", fail)
    with pytest.raises(RuntimeError), Session(database) as session, session.begin():
        merge_players(session, saved.kept, saved.merged, REVIEWER, ["name"])
    with Session(database) as session:
        assert snapshot(session) == before


def test_wrong_totals_stop_the_merge(session, season, monkeypatch):
    # As if a bug had left the events behind
    monkeypatch.setattr(merging, "totals_for", lambda session, ids: {player_id: Totals(matches=5) for player_id in ids})
    with pytest.raises(RuntimeError, match="don't add up"):
        merge_players(session, season.kept, season.merged, REVIEWER)


@pytest.mark.parametrize("second_merge", ["the same", "the other way round"])
def test_two_merges_at_once(client, database, saved, second_merge):
    first = {"keep_id": saved.kept, "merge_id": saved.merged, "user": REVIEWER}
    second = first if second_merge == "the same" else {"keep_id": saved.merged, "merge_id": saved.kept, "user": REVIEWER}
    ready = Barrier(2)

    def press_merge(body):
        ready.wait()
        return client.post("/merges", json=body).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(press_merge, [first, second])) == [201, 409]
    with Session(database) as session:
        assert session.scalar(select(func.count()).select_from(Merge)) == 1
        assert session.scalar(select(func.count()).select_from(Event)) == 5


def test_a_live_event_waits_for_the_merge_and_goes_to_the_kept_record(database, saved):
    def send_event():
        with Session(database) as session, session.begin():
            return record_event(session, saved.second, saved.merged, "goal", 65).player_id

    with ThreadPoolExecutor(1) as pool, Session(database) as session:
        with session.begin():
            merge_players(session, saved.kept, saved.merged, REVIEWER)
            sent = pool.submit(send_event)
            # Wait until the event is held up by the merge, which is not saved yet
            waiting = text("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() AND wait_event_type = 'Lock'")
            deadline = time.monotonic() + 10
            while not session.scalar(waiting) and time.monotonic() < deadline:
                time.sleep(0.02)
                # Without this, the first answer is repeated for the whole transaction
                session.execute(text("SELECT pg_stat_clear_snapshot()"))
            assert session.scalar(waiting) == 1
            assert not sent.done()
        assert sent.result(timeout=10) == saved.kept
        assert totals_for(session, [saved.kept])[saved.kept].goals == 3


# The API

def test_reviewing_and_merging_through_the_api(client, saved):
    pair = client.get("/duplicates").json()["pairs"][0]
    assert {pair["first"]["id"], pair["second"]["id"]} == {saved.kept, saved.merged}

    preview = client.post("/merges/preview", json={"keep_id": saved.kept, "merge_id": saved.merged}).json()
    assert preview["kept"]["id"] == saved.kept
    assert preview["suggested_details"] == ["position"]

    body = {"keep_id": saved.kept, "merge_id": saved.merged, "take_from_merged": ["position"]}
    assert client.post("/merges", json={**body, "user": "Amina"}).status_code == 403
    reply = client.post("/merges", json={**body, "user": REVIEWER})
    assert reply.status_code == 201
    assert (reply.json()["player"]["position"], reply.json()["player"]["totals"]["goals"]) == ("Forward", 2)
    assert client.get(f"/players/{saved.merged}").json() == reply.json()["player"]
    assert client.get("/duplicates").json() == {"pairs": []}


def test_marking_a_pair_as_different_people(client, saved):
    body = {"first_id": saved.merged, "second_id": saved.kept, "reason": "Brothers"}
    assert client.post("/duplicates/dismiss", json={**body, "user": "Peter"}).status_code == 403
    for _ in range(2):
        assert client.post("/duplicates/dismiss", json={**body, "user": REVIEWER}).status_code == 204
    assert client.get("/duplicates").json() == {"pairs": []}


def test_events_through_the_api(client, saved):
    goal = {"player_id": saved.kept, "kind": "goal", "minute": 80}
    assert client.post(f"/matches/{saved.first}/events", json=goal).status_code == 201
    # Did not play in the second match
    assert client.post(f"/matches/{saved.second}/events", json=goal).status_code == 404
    assert client.post(f"/matches/{saved.first}/events", json={**goal, "player_id": 999_999}).status_code == 404


def test_unknown_players(client, database):
    for path in ("/merges/preview", "/merges"):
        assert client.post(path, json={"keep_id": 999_998, "merge_id": 999_999, "user": REVIEWER}).status_code == 404

