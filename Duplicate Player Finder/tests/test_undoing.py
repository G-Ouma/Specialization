from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier

import pytest
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app import undoing
from app.matching import find_suspected_pairs
from app.merging import MergeRefused, merge_players, preview_merge
from app.models import Appearance, Event, Merge, MergeChange, Player
from app.players import Totals, record_event
from app.sample_data import make_dataset, save
from app.undoing import MergeNotFound, undo_merge
from tests.seasons import REVIEWER, snapshot

CHANGED_BY_A_MERGE = ("players", "appearances", "events")


def data(session):
    """The players and their matches, without the log."""
    session.expire_all()
    rows = snapshot(session)
    return {table: rows[table] for table in CHANGED_BY_A_MERGE}


def merge(session, season, **choices):
    return merge_players(session, season.kept, season.merged, REVIEWER, **choices).id


def undo(session, merge_id):
    return undo_merge(session, merge_id, REVIEWER, "Two different people")


# Everything goes back

def test_undo_puts_back_every_row(session, season):
    season.play(season.first, season.merged, 30, "shot")
    before = data(session)
    merge_id = merge(session, season, take_from_merged=["name", "position"], minutes={season.first: 85})
    assert data(session) != before

    report = undo(session, merge_id)
    assert data(session) == before
    assert (report.added_since, report.changed_since) == ([], [])


def test_details_of_every_kind_go_back(session, season):
    other = season.player("Bryan Otieno", date_of_birth=date(2001, 10, 4), team_id=season.away.id, position="Defender", shirt_number=4)
    before = data(session)
    done = merge_players(session, season.kept, other, REVIEWER, ["name", "date_of_birth", "team_id", "position", "shirt_number"])
    undo(session, done.id)
    assert data(session) == before


def test_merging_and_undoing_the_whole_made_up_season(session):
    made_up = make_dataset()
    ids = save(session, made_up)
    before, pairs = data(session), len(find_suspected_pairs(session))
    merges = []
    for pair in made_up.duplicates:
        kept, merged = ids[pair.original], ids[pair.copy]
        shared = preview_merge(session, kept, merged).shared
        merges.append(merge_players(session, kept, merged, REVIEWER, ["name"], {match.match_id: match.suggested_minutes for match in shared}).id)
    assert find_suspected_pairs(session) == []

    for merge_id in merges:
        undo(session, merge_id)
    assert data(session) == before
    assert len(find_suspected_pairs(session)) == pairs


def test_the_log_is_kept(session, season):
    merge_id = merge(session, season)
    changes = session.query(MergeChange).count()
    undo(session, merge_id)
    entry = session.get(Merge, merge_id, populate_existing=True)
    assert (entry.undone_by, entry.undo_reason) == (REVIEWER, "Two different people")
    assert entry.undone_at > entry.created_at
    assert session.query(MergeChange).count() == changes


def test_the_pair_can_be_merged_again(session, season):
    undo(session, merge(session, season))
    again = merge(session, season)
    assert season.totals(season.kept).matches == 2
    undo(session, again)
    assert season.totals(season.kept).matches == 1


# Things entered or changed after the merge

def test_new_matches_stay_with_the_kept_record(session, season):
    merge_id = merge(session, season)
    third = season.match(15)
    season.play(third, season.kept, 90, "goal", "goal")

    added = undo(session, merge_id).added_since
    assert [(item.match_id, item.new_match, item.events, item.player_id) for item in added] == [(third, True, 2, season.kept)]
    assert season.totals(season.kept) == Totals(matches=2, minutes=180, goals=3, shots=4)
    assert season.totals(season.merged) == Totals(matches=1, minutes=70, goals=1, assists=1, shots=1, yellow_cards=1)


def test_a_new_event_follows_the_match_it_happened_in(session, season):
    merge_id = merge(session, season)
    # The second match belonged to the hidden record, so the goal must go back with it
    record_event(session, season.second, season.merged, "goal", 65)
    record_event(session, season.first, season.kept, "assist", 20)

    added = undo(session, merge_id).added_since
    assert [(item.match_id, item.new_match, item.events, item.player_id) for item in added] == [
        (season.first, False, 1, season.kept), (season.second, False, 1, season.merged),
    ]
    assert season.totals(season.kept).assists == 1
    assert season.totals(season.merged).goals == 2


def test_details_corrected_since_are_left_alone(session, season):
    merge_id = merge(session, season, take_from_merged=["name", "position"])
    session.get(Player, season.kept).name = "Brian Ouma Otieno"
    session.flush()

    report = undo(session, merge_id)
    kept = session.get(Player, season.kept)
    assert (kept.name, kept.position) == ("Brian Ouma Otieno", None)
    assert report.changed_since == ["Name is now Brian Ouma Otieno. It stays, instead of going back to Brian Otieno"]


def test_minutes_corrected_since_are_left_alone(session, season):
    season.play(season.first, season.merged, 30)
    merge_id = merge(session, season, minutes={season.first: 85})
    session.execute(update(Appearance).where(Appearance.match_id == season.first).values(minutes=80))

    report = undo(session, merge_id)
    assert report.changed_since == ["Minutes in Home FC v Away FC are now 80. They stay, instead of going back to 90"]
    assert season.totals(season.kept).minutes == 80


def test_events_corrected_since_are_left_alone(session, season):
    other = season.player("Kevin Ouma")
    season.play(season.second, other, 90)
    merge_id = merge(session, season)
    # The goal was really Kevin's, and the card was a mistake
    session.execute(update(Event).where(Event.match_id == season.second, Event.kind == "goal").values(player_id=other))
    session.execute(delete(Event).where(Event.match_id == season.second, Event.kind == "yellow_card"))

    report = undo(session, merge_id)
    assert report.changed_since == ["2 moved events were corrected or deleted since, so they stay that way"]
    assert season.totals(other).goals == 1
    assert season.totals(season.merged) == Totals(matches=1, minutes=70, assists=1)


# When undo is refused or fails

def test_the_newest_merge_is_undone_first(session, season):
    before = data(session)
    other = season.player("B. Otieno")
    first = merge(session, season)
    second = merge_players(session, other, season.kept, REVIEWER).id
    with pytest.raises(MergeRefused, match=f"Undo merge {second} first"):
        undo(session, first)
    undo(session, second)
    undo(session, first)
    session.execute(delete(MergeChange).where(MergeChange.merge_id == second))
    session.execute(delete(Merge).where(Merge.id == second))
    session.execute(delete(Player).where(Player.id == other))
    assert data(session) == before


def test_an_unknown_merge(session):
    with pytest.raises(MergeNotFound):
        undo(session, 999_999)


def test_a_failure_halfway_changes_nothing(database, saved, monkeypatch):
    with Session(database) as session, session.begin():
        merge_id = merge(session, saved)
    with Session(database) as session:
        before = snapshot(session)

    def fail(*args):
        raise RuntimeError("Something broke")

    monkeypatch.setattr(undoing, "check_nothing_lost", fail)
    with pytest.raises(RuntimeError), Session(database) as session, session.begin():
        undo(session, merge_id)
    with Session(database) as session:
        assert snapshot(session) == before


# The API

@pytest.fixture
def merged(client, saved):
    reply = client.post("/merges", json={"keep_id": saved.kept, "merge_id": saved.merged, "user": REVIEWER, "reason": "Same licence number"})
    return reply.json()["merge_id"]


def test_the_history(client, saved, merged):
    line = client.get("/merges").json()["merges"][0]
    assert (line["id"], line["kept_id"], line["merged_id"]) == (merged, saved.kept, saved.merged)
    assert (line["merged_by"], line["reason"], line["undone_at"]) == (REVIEWER, "Same licence number", None)


def test_the_history_keeps_the_old_name_and_a_reason(client, saved):
    client.post("/merges", json={"keep_id": saved.kept, "merge_id": saved.merged, "user": REVIEWER, "take_from_merged": ["name"]})
    line = client.get("/merges").json()["merges"][0]
    assert (line["merged_name"], line["kept_name"]) == ("Bryan Otieno", "Brian Otieno")
    # Nobody typed a reason, so it says why they looked the same
    assert line["reason"] == "name spelled differently, same club"


def test_the_preview_shows_the_undo_and_changes_nothing(client, database, saved, merged):
    with Session(database) as session:
        before = snapshot(session)
    preview = client.post(f"/merges/{merged}/undo/preview").json()
    with Session(database) as session:
        assert snapshot(session) == before
    assert client.post(f"/merges/{merged}/undo", json={"user": REVIEWER, "reason": "Brothers"}).json() == preview
    assert (preview["kept"]["totals"]["matches"], preview["restored"]["totals"]["matches"]) == (1, 1)


def test_who_can_undo(client, merged):
    assert client.post(f"/merges/{merged}/undo", json={"user": "Amina", "reason": "Brothers"}).status_code == 403
    assert client.post(f"/merges/{merged}/undo", json={"user": REVIEWER, "reason": " "}).status_code == 422
    assert client.post("/merges/999999/undo/preview").status_code == 404


def test_two_people_undoing_at_once(client, database, saved, merged):
    ready = Barrier(2)

    def press_undo(_):
        ready.wait()
        return client.post(f"/merges/{merged}/undo", json={"user": REVIEWER, "reason": "Brothers"}).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(press_undo, range(2))) == [200, 409]
    with Session(database) as session:
        assert session.scalars(select(Player.id).where(Player.merged_into_id.is_not(None))).all() == []
