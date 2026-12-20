import csv
from collections import Counter

from app.database import TestSessionLocal
from app.import_data import import_player_statistics
from app.models import Player, PlayerStatistics, Competition
from app.statsbomb import (
    CSV_FIELDS, add_match, build_rows, count_event, count_keeper_event, keeper_fields, minutes_in_position,
    on_target_scale, period_ends, season_label, write_csv
)


def event(kind, player_id=1, team_id=10, period=1, minute=10, location=(60.0, 40.0), **details):
    return {"type": {"name": kind}, "period": period, "minute": minute, "second": 0,
            "player": {"id": player_id}, "team": {"id": team_id}, "location": list(location), **details}


def full_match_events():
    return [event("Half End", period=1, minute=46), event("Half End", period=2, minute=93)]


def lineup(player_id=1, team_id=10, positions=None, name="Test Player"):
    if positions is None:
        positions = [{"position": "Center Forward", "from": "00:00", "to": None, "from_period": 1, "to_period": None, "start_reason": "Starting XI"}]
    return [{"team_id": team_id, "team_name": "Test FC", "lineup": [
        {"player_id": player_id, "player_name": name, "player_nickname": None, "country": {"name": "Kenya"}, "positions": positions}
    ]}]


def test_season_label():
    assert season_label("2015/2016") == "2015-16"
    assert season_label("2023") == "2023"


def test_minutes_for_a_full_match_include_added_time():
    ends = period_ends(full_match_events())
    position = {"from": "00:00", "to": None, "from_period": 1, "to_period": None}

    assert minutes_in_position(position, ends) == 46 + 48


def test_minutes_for_a_substitute():
    ends = period_ends(full_match_events())
    position = {"from": "60:00", "to": None, "from_period": 2, "to_period": None}

    assert minutes_in_position(position, ends) == 33


def test_minutes_for_a_player_taken_off_in_the_first_half():
    ends = period_ends(full_match_events())
    position = {"from": "00:00", "to": "30:00", "from_period": 1, "to_period": 1}

    assert minutes_in_position(position, ends) == 30


def test_goal_and_shot_are_counted():
    counts = Counter()
    count_event(counts, event("Shot", location=(110, 40), shot={"outcome": {"name": "Goal"}}))

    assert counts["shots"] == 1
    assert counts["goals"] == 1
    assert counts["box_touches"] == 1


def test_assist_and_key_pass_both_count_as_chances_created():
    counts = Counter()
    count_event(counts, event("Pass", **{"pass": {"goal_assist": True, "end_location": [100, 40]}}))
    count_event(counts, event("Pass", **{"pass": {"shot_assist": True, "end_location": [100, 40]}}))

    assert counts["assists"] == 1
    assert counts["key_passes"] == 1
    assert counts["chances_created"] == 2
    assert counts["passes_complete"] == 2
    assert counts["progressive_passes_complete"] == 2


def test_incomplete_pass_and_throw_in():
    counts = Counter()
    count_event(counts, event("Pass", **{"pass": {"outcome": {"name": "Incomplete"}, "end_location": [61, 40]}}))
    count_event(counts, event("Pass", **{"pass": {"type": {"name": "Throw-in"}, "end_location": [61, 40]}}))

    assert counts["passes_incomplete"] == 1
    assert counts["passes_complete"] == 0


def test_tackles_aerials_and_cards():
    counts = Counter()
    count_event(counts, event("Duel", duel={"type": {"name": "Tackle"}, "outcome": {"name": "Won"}}))
    count_event(counts, event("Duel", duel={"type": {"name": "Tackle"}, "outcome": {"name": "Lost In Play"}}))
    count_event(counts, event("Duel", duel={"type": {"name": "Aerial Lost"}}))
    count_event(counts, event("Clearance", clearance={"aerial_won": True}))
    count_event(counts, event("Foul Committed", foul_committed={"card": {"name": "Yellow Card"}}))

    assert (counts["tackles_won"], counts["tackles_lost"]) == (1, 1)
    assert (counts["aerial_duels_won"], counts["aerial_duels_lost"]) == (1, 1)
    assert (counts["fouls_committed"], counts["yellow_cards"]) == (1, 1)


def test_build_rows_from_a_match():
    events = full_match_events() + [event("Shot", minute=20, shot={"outcome": {"name": "Goal"}})]
    records, players = {}, {}
    add_match(records, players, events, lineup())

    [row] = build_rows(records, players, "Test League", "Kenya", "2025-26")

    assert row["player_external_id"] == "statsbomb:1"
    assert row["position"] == "Striker"
    assert row["nationality"] == "Kenya"
    assert row["matches"] == 1 and row["estimated_starts"] == 1
    assert row["goals"] == 1
    assert row["estimated_minutes"] == 94
    assert row["goals_per_90"] == round(90 / 94, 2)


def test_unused_substitutes_are_left_out():
    records, players = {}, {}
    add_match(records, players, full_match_events(), lineup(positions=[]))

    assert records == {}


def write_sample(path, rows):
    base = {field: 0 for field in CSV_FIELDS}
    full_rows = [{**base, **row} for row in rows]
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(full_rows)


def sample_row(**values):
    row = {
        "player_external_id": "statsbomb:1", "player": "Sam Striker", "nationality": "Kenya",
        "team_external_id": "statsbomb:10", "team": "Nairobi FC",
        "competition": "Premier League", "country": "Kenya", "season": "2025-26",
        "position": "Striker", "goals": 9, "estimated_minutes": 1800, "matches": 20, "estimated_starts": 20,
        "pass_accuracy": 80.0,
    }
    row.update(values)
    return row


def test_import_creates_and_then_updates_records(tmp_path):
    data_file = tmp_path / "sample.csv"
    write_sample(data_file, [sample_row()])
    import_player_statistics(data_file, replace=True, session_factory=TestSessionLocal)

    write_sample(data_file, [sample_row(goals=12)])
    import_player_statistics(data_file, session_factory=TestSessionLocal)

    with TestSessionLocal() as session:
        [statistics] = session.query(PlayerStatistics).all()
        assert statistics.goals == 12
        assert statistics.position == "Striker"
        assert statistics.player.nationality == "Kenya"


def test_same_league_name_in_two_countries_stays_separate(tmp_path):
    data_file = tmp_path / "sample.csv"
    write_sample(data_file, [
        sample_row(),
        sample_row(player_external_id="statsbomb:2", player="Eddie England", team_external_id="statsbomb:20", team="London FC", country="England"),
    ])
    import_player_statistics(data_file, replace=True, session_factory=TestSessionLocal)

    with TestSessionLocal() as session:
        assert sorted(c.country for c in session.query(Competition)) == ["England", "Kenya"]


def test_players_with_the_same_name_stay_separate(tmp_path):
    data_file = tmp_path / "sample.csv"
    write_sample(data_file, [sample_row(), sample_row(player_external_id="statsbomb:2", team_external_id="statsbomb:20", team="Other FC")])
    import_player_statistics(data_file, replace=True, session_factory=TestSessionLocal)

    with TestSessionLocal() as session:
        assert session.query(Player).filter_by(name="Sam Striker").count() == 2


def test_main_position_comes_from_the_record_with_most_minutes(tmp_path):
    data_file = tmp_path / "sample.csv"
    write_sample(data_file, [
        sample_row(position="Winger", estimated_minutes=400),
        sample_row(team_external_id="statsbomb:20", team="Other FC", position="Striker", estimated_minutes=1500),
    ])
    import_player_statistics(data_file, replace=True, session_factory=TestSessionLocal)

    with TestSessionLocal() as session:
        assert session.query(Player).one().position == "Striker"


def test_invalid_rows_are_skipped(tmp_path):
    data_file = tmp_path / "sample.csv"
    write_sample(data_file, [sample_row(pass_accuracy=150.0)])

    valid, invalid = import_player_statistics(data_file, replace=True, session_factory=TestSessionLocal)

    assert (valid, invalid) == (0, 1)


def test_write_csv_round_trip(tmp_path):
    output = tmp_path / "out.csv"
    write_csv([{field: "" for field in CSV_FIELDS} | sample_row()], output)

    with open(output, encoding="utf-8") as handle:
        assert next(csv.DictReader(handle))["player"] == "Sam Striker"


def keeper_event(kind, outcome=None, related=()):
    details = {"type": {"name": kind}}
    if outcome:
        details["outcome"] = {"name": outcome}
    return event("Goal Keeper", goalkeeper=details, related_events=list(related))


def test_keeper_saves_goals_catches_punches_and_sweeping_are_counted():
    record = {"counts": Counter()}
    shot_xg = {"shot-1": 0.3, "shot-2": 0.5}

    count_keeper_event(record, keeper_event("Shot Saved", "Success", ["shot-1"]), shot_xg)
    count_keeper_event(record, keeper_event("Goal Conceded", related=["shot-2"]), shot_xg)
    count_keeper_event(record, keeper_event("Collected", "Success"), shot_xg)
    count_keeper_event(record, keeper_event("Collected", "Fail"), shot_xg)
    count_keeper_event(record, keeper_event("Punch"), shot_xg)
    count_keeper_event(record, keeper_event("Keeper Sweeper", "Clear"), shot_xg)
    count_keeper_event(record, keeper_event("Shot Faced"), shot_xg)

    counts = record["counts"]
    assert (counts["saves"], counts["goals_conceded"], counts["claims"], counts["punches"], counts["sweeper_actions"]) == (1, 1, 1, 1, 1)
    assert record["xg_faced"] == 0.8


def test_goals_prevented_compares_with_an_average_keeper():
    counts = Counter(saves=8, goals_conceded=2, claims=3, punches=1)

    fields = keeper_fields(counts, xg_faced=2.0, minutes=900, scale=1.5)

    assert fields["shots_on_target_faced"] == 10
    assert fields["save_percentage"] == 80.0
    # An average keeper lets in 2.0 x 1.5 = 3 goals from these shots; this one let in 2
    assert fields["goals_prevented"] == 1.0
    assert fields["goals_prevented_per_90"] == 0.1
    assert fields["high_balls_per_90"] == 0.4


def test_outfield_players_have_no_goalkeeping_rates():
    fields = keeper_fields(Counter(), xg_faced=0.0, minutes=900)

    assert fields["save_percentage"] is None
    assert fields["goals_prevented"] is None


def test_league_scale_makes_the_average_keeper_prevent_nothing():
    records = {
        1: {"counts": Counter(goals_conceded=30), "xg_faced": 20.0},
        2: {"counts": Counter(goals_conceded=15), "xg_faced": 10.0},
        3: {"counts": Counter()},
    }

    assert on_target_scale(records) == 1.5
    assert on_target_scale({}) == 1.0
