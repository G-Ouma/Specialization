"""Build season statistics per player from StatsBomb Open Data.

StatsBomb publishes match events and lineups for some competitions at
https://github.com/statsbomb/open-data. Anyone who shares analysis based on it
must credit StatsBomb as the data source.

This module downloads the events and lineups of each match, turns them into one
row per player, team, competition and season, and writes those rows to a CSV in
data/processed. `python -m app.import_data` then loads that CSV into the database.

    python -m app.statsbomb            # the default competitions below
    python -m app.statsbomb --list     # every competition StatsBomb offers
"""

import argparse
import csv
import json
import time
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA_URL = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"

PROJECT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_FILE = PROJECT_DIR / "data" / "processed" / "statsbomb_player_seasons.csv"

# Competitions with every match of the season available. StatsBomb holds only
# some matches of other seasons, which would skew rankings and percentiles.
DEFAULT_COMPETITIONS = [
    ("Premier League", "2015/2016"),
    ("La Liga", "2015/2016"),
    ("Serie A", "2015/2016"),
    ("Ligue 1", "2015/2016"),
    ("African Cup of Nations", "2023"),
]

# StatsBomb's 25 positions grouped into the app's seven
POSITION_GROUPS = {
    "Goalkeeper": "Goalkeeper",
    "Center Back": "Centre Back",
    "Left Center Back": "Centre Back",
    "Right Center Back": "Centre Back",
    "Left Back": "Fullback",
    "Right Back": "Fullback",
    "Left Wing Back": "Fullback",
    "Right Wing Back": "Fullback",
    "Center Defensive Midfield": "Midfielder",
    "Left Defensive Midfield": "Midfielder",
    "Right Defensive Midfield": "Midfielder",
    "Center Midfield": "Midfielder",
    "Left Center Midfield": "Midfielder",
    "Right Center Midfield": "Midfielder",
    "Left Midfield": "Midfielder",
    "Right Midfield": "Midfielder",
    "Center Attacking Midfield": "Attacking Midfielder",
    "Left Attacking Midfield": "Attacking Midfielder",
    "Right Attacking Midfield": "Attacking Midfielder",
    "Left Wing": "Winger",
    "Right Wing": "Winger",
    "Center Forward": "Striker",
    "Left Center Forward": "Striker",
    "Right Center Forward": "Striker",
    "Secondary Striker": "Striker",
}

# Clock minute at which each period starts. Period 5 is a penalty shootout and is ignored.
PERIOD_START = {1: 0, 2: 45, 3: 90, 4: 105}

# StatsBomb pitch: 120 x 80 yards, attacking towards x = 120
PENALTY_BOX_X = 102
PENALTY_BOX_Y = (18, 62)
PROGRESSIVE_PASS_YARDS = 10

COUNT_FIELDS = [
    "passes_complete", "passes_incomplete",
    "goals", "assists", "shots",
    "fouls_committed", "yellow_cards", "red_cards",
    "tackles_won", "tackles_lost",
    "interceptions", "clearances", "blocks",
    "crosses_attempted", "crosses_complete",
    "ball_won_opponent_half", "ball_won_own_half",
    "ball_lost_own_half", "ball_lost_opponent_half",
    "dribbles", "box_carries", "box_touches",
    "progressive_passes_complete", "progressive_passes_incomplete",
    "chances_created", "key_passes",
    "aerial_duels_won", "aerial_duels_lost",
    # Goalkeeping
    "saves", "goals_conceded", "claims", "punches", "sweeper_actions",
]

PER_90_FIELDS = {
    "passes_complete_per_90": "passes_complete",
    "passes_incomplete_per_90": "passes_incomplete",
    "goals_per_90": "goals",
    "assists_per_90": "assists",
    "shots_per_90": "shots",
    "fouls_committed_per_90": "fouls_committed",
    "tackles_won_per_90": "tackles_won",
    "tackles_lost_per_90": "tackles_lost",
    "interceptions_per_90": "interceptions",
    "crosses_attempted_per_90": "crosses_attempted",
    "crosses_complete_per_90": "crosses_complete",
    "ball_won_opponent_per_90": "ball_won_opponent_half",
    "ball_won_own_per_90": "ball_won_own_half",
    "ball_lost_own_per_90": "ball_lost_own_half",
    "ball_lost_opponent_per_90": "ball_lost_opponent_half",
    "dribbles_per_90": "dribbles",
    "box_carries_per_90": "box_carries",
    "box_touches_per_90": "box_touches",
    "progressive_passes_complete_per_90": "progressive_passes_complete",
    "progressive_passes_incomplete_per_90": "progressive_passes_incomplete",
    "sweeper_actions_per_90": "sweeper_actions",
}

# Goalkeeper events (StatsBomb "Goal Keeper" type) that end a shot on target
KEEPER_SAVES = {"Shot Saved", "Shot Saved to Post", "Penalty Saved", "Penalty Saved to Post", "Save"}
KEEPER_GOALS = {"Goal Conceded", "Penalty Conceded"}
CLAIM_FAILED = {"Fail"}

IDENTITY_FIELDS = [
    "player_external_id", "player", "nationality",
    "team_external_id", "team",
    "competition", "country", "season", "position",
]

STAT_FIELDS = [field for field in COUNT_FIELDS if field != "aerial_duels_lost"] + [
    "total_tackles", "tackle_success_rate", "pass_accuracy", "cross_accuracy",
    "aerial_duels_total", "aerial_duels_success_rate",
    "shots_on_target_faced", "save_percentage", "xg_on_target_faced", "goals_prevented",
    "goals_prevented_per_90", "high_balls_per_90",
    "estimated_minutes", "matches", "estimated_starts", "estimated_sub_apps", "estimated_90s",
    *PER_90_FIELDS,
]

CSV_FIELDS = IDENTITY_FIELDS + STAT_FIELDS

TACKLE_WON = {"Won", "Success", "Success In Play", "Success Out"}
TACKLE_LOST = {"Lost", "Lost In Play", "Lost Out"}


def fetch_json(path, attempts=4):
    url = f"{DATA_URL}/{path}"
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                return json.load(response)
        except Exception:
            if attempt == attempts - 1:
                raise
            time.sleep(2 ** attempt)


def season_label(statsbomb_season):
    """'2015/2016' -> '2015-16', matching the app's season names. '2023' stays '2023'."""
    if "/" in statsbomb_season:
        start, end = statsbomb_season.split("/")
        return f"{start}-{end[-2:]}"
    return statsbomb_season


def clock_minutes(clock):
    minutes, seconds = clock.split(":")
    return int(minutes) + int(seconds) / 60


def in_penalty_box(location):
    return bool(location) and location[0] >= PENALTY_BOX_X and PENALTY_BOX_Y[0] <= location[1] <= PENALTY_BOX_Y[1]


def period_ends(events):
    """Clock minute at which each period ended, taken from the last event of the period."""
    ends = {}
    for event in events:
        period = event["period"]
        if period in PERIOD_START:
            ends[period] = max(ends.get(period, 0), event["minute"] + event["second"] / 60)
    return ends


def minutes_in_position(position, ends):
    """Minutes spent in one lineup position, adding up each period it covers."""
    last_period = max(ends)
    start_period = position["from_period"]
    end_period = position["to_period"] or last_period
    total = 0.0

    for period in range(start_period, end_period + 1):
        if period not in ends:
            continue
        start = clock_minutes(position["from"]) if period == start_period else PERIOD_START[period]
        end = clock_minutes(position["to"]) if period == end_period and position["to"] else ends[period]
        total += max(0.0, end - start)

    return total


def new_player_record():
    return {"counts": Counter(), "minutes": 0.0, "position_minutes": Counter(), "matches": 0, "starts": 0}


def add_match(records, players, events, lineups):
    """Add one match's lineups and events to the running per-player records."""
    ends = period_ends(events)
    if not ends:
        return

    for team_lineup in lineups:
        team = team_lineup["team_id"], team_lineup["team_name"]

        for entry in team_lineup["lineup"]:
            positions = entry.get("positions") or []
            if not positions:
                continue  # an unused substitute

            key = (entry["player_id"], team[0])
            record = records.setdefault(key, new_player_record())
            record["team"] = team
            record["matches"] += 1
            record["starts"] += positions[0].get("start_reason") == "Starting XI"

            for position in positions:
                minutes = minutes_in_position(position, ends)
                record["minutes"] += minutes
                record["position_minutes"][position["position"]] += minutes

            players[entry["player_id"]] = {
                "name": entry.get("player_nickname") or entry["player_name"],
                "nationality": (entry.get("country") or {}).get("name"),
            }

    # Expected goals of every shot, so a keeper's save or goal conceded can look up the shot it faced
    shot_xg = {event.get("id"): event["shot"].get("statsbomb_xg") or 0.0 for event in events if event["type"]["name"] == "Shot"}

    for event in events:
        if event["period"] not in PERIOD_START or "player" not in event:
            continue

        key = (event["player"]["id"], event["team"]["id"])
        record = records.get(key)
        if record is None:
            continue
        count_event(record["counts"], event)
        if event["type"]["name"] == "Goal Keeper":
            count_keeper_event(record, event, shot_xg)


def count_keeper_event(record, event, shot_xg):
    """Saves, goals conceded, the expected goals of those shots, catches, punches and sweeping."""
    counts = record["counts"]
    details = event.get("goalkeeper") or {}
    kind = (details.get("type") or {}).get("name")
    outcome = (details.get("outcome") or {}).get("name")

    if kind in KEEPER_SAVES or kind in KEEPER_GOALS:
        counts["saves" if kind in KEEPER_SAVES else "goals_conceded"] += 1
        shot = next((shot_xg[related] for related in event.get("related_events", []) if related in shot_xg), 0.0)
        record["xg_faced"] = record.get("xg_faced", 0.0) + shot
    elif kind == "Collected" and outcome not in CLAIM_FAILED:
        counts["claims"] += 1
    elif kind == "Punch":
        counts["punches"] += 1
    elif kind in ("Keeper Sweeper", "Smother"):
        counts["sweeper_actions"] += 1


def count_event(counts, event):
    kind = event["type"]["name"]
    location = event.get("location")
    own_half = bool(location) and location[0] < 60

    if kind == "Pass":
        details = event["pass"]
        pass_type = (details.get("type") or {}).get("name")
        if pass_type == "Throw-in":
            return
        complete = "outcome" not in details
        counts["passes_complete" if complete else "passes_incomplete"] += 1

        if details.get("goal_assist"):
            counts["assists"] += 1
            counts["chances_created"] += 1
        elif details.get("shot_assist"):
            counts["key_passes"] += 1
            counts["chances_created"] += 1

        if details.get("cross"):
            counts["crosses_attempted"] += 1
            counts["crosses_complete"] += complete

        end = details.get("end_location")
        if location and end and end[0] - location[0] >= PROGRESSIVE_PASS_YARDS and end[0] >= 60:
            counts["progressive_passes_complete" if complete else "progressive_passes_incomplete"] += 1

        if details.get("aerial_won"):
            counts["aerial_duels_won"] += 1

    elif kind == "Shot":
        counts["shots"] += 1
        if event["shot"]["outcome"]["name"] == "Goal":
            counts["goals"] += 1
        if event["shot"].get("aerial_won"):
            counts["aerial_duels_won"] += 1
        if in_penalty_box(location):
            counts["box_touches"] += 1

    elif kind == "Ball Receipt*":
        if "ball_receipt" not in event and in_penalty_box(location):
            counts["box_touches"] += 1

    elif kind == "Carry":
        end = event["carry"].get("end_location")
        if end and in_penalty_box(end) and not in_penalty_box(location):
            counts["box_carries"] += 1

    elif kind == "Dribble":
        if event["dribble"]["outcome"]["name"] == "Complete":
            counts["dribbles"] += 1

    elif kind == "Duel":
        duel = event["duel"]
        duel_type = duel["type"]["name"]
        outcome = (duel.get("outcome") or {}).get("name")
        if duel_type == "Tackle" and outcome in TACKLE_WON:
            counts["tackles_won"] += 1
        elif duel_type == "Tackle" and outcome in TACKLE_LOST:
            counts["tackles_lost"] += 1
        elif duel_type == "Aerial Lost":
            counts["aerial_duels_lost"] += 1

    elif kind == "Interception":
        counts["interceptions"] += 1
    elif kind == "Clearance":
        counts["clearances"] += 1
        if event["clearance"].get("aerial_won"):
            counts["aerial_duels_won"] += 1
    elif kind == "Block":
        counts["blocks"] += 1
    elif kind == "Miscontrol":
        if event.get("miscontrol", {}).get("aerial_won"):
            counts["aerial_duels_won"] += 1
        counts["ball_lost_own_half" if own_half else "ball_lost_opponent_half"] += 1
    elif kind == "Dispossessed":
        counts["ball_lost_own_half" if own_half else "ball_lost_opponent_half"] += 1
    elif kind == "Ball Recovery":
        if not event.get("ball_recovery", {}).get("recovery_failure"):
            counts["ball_won_own_half" if own_half else "ball_won_opponent_half"] += 1

    if kind in ("Foul Committed", "Bad Behaviour"):
        if kind == "Foul Committed":
            counts["fouls_committed"] += 1
        card = (event.get("foul_committed") or event.get("bad_behaviour") or {}).get("card", {}).get("name")
        if card == "Yellow Card":
            counts["yellow_cards"] += 1
        elif card in ("Red Card", "Second Yellow"):
            counts["red_cards"] += 1


def percentage(part, whole):
    return round(part / whole * 100, 2) if whole else None


def on_target_scale(records):
    """How many goals one unit of xG on target turned into in this league and season.

    StatsBomb xG is measured before the shot, so shots that hit the target go in more often
    than their xG says. Scaling by the league's own rate makes an average keeper prevent 0 goals.
    """
    xg = sum(record.get("xg_faced", 0.0) for record in records.values())
    goals = sum(record["counts"]["goals_conceded"] for record in records.values())
    return goals / xg if xg else 1.0


def keeper_fields(counts, xg_faced, minutes, scale=1.0):
    """Shot stopping and dealing with crosses.

    Goals prevented = goals an average keeper would let in from the shots on target faced
    (their xG times the league's scale) minus the goals actually let in.
    """
    on_target = counts["saves"] + counts["goals_conceded"]
    prevented = round(xg_faced * scale - counts["goals_conceded"], 2) if on_target else None
    return {
        "shots_on_target_faced": on_target,
        "save_percentage": percentage(counts["saves"], on_target),
        "xg_on_target_faced": round(xg_faced * scale, 2) if on_target else None,
        "goals_prevented": prevented,
        "goals_prevented_per_90": round(prevented / minutes * 90, 3) if prevented is not None and minutes else None,
        "high_balls_per_90": round((counts["claims"] + counts["punches"]) / minutes * 90, 2) if minutes else None,
    }


def build_rows(records, players, competition, country, season):
    rows = []
    scale = on_target_scale(records)

    for (player_id, _), record in records.items():
        counts = record["counts"]
        minutes = round(record["minutes"], 1)
        main_position = record["position_minutes"].most_common(1)[0][0] if record["position_minutes"] else None
        team_id, team_name = record["team"]
        player = players[player_id]

        row = {
            "player_external_id": f"statsbomb:{player_id}",
            "player": player["name"],
            "nationality": player["nationality"],
            "team_external_id": f"statsbomb:{team_id}",
            "team": team_name,
            "competition": competition,
            "country": country,
            "season": season,
            "position": POSITION_GROUPS.get(main_position),
        }
        row.update({field: counts[field] for field in COUNT_FIELDS if field != "aerial_duels_lost"})

        tackles = counts["tackles_won"] + counts["tackles_lost"]
        aerials = counts["aerial_duels_won"] + counts["aerial_duels_lost"]
        row.update({
            "total_tackles": tackles,
            "tackle_success_rate": percentage(counts["tackles_won"], tackles),
            "pass_accuracy": percentage(counts["passes_complete"], counts["passes_complete"] + counts["passes_incomplete"]),
            "cross_accuracy": percentage(counts["crosses_complete"], counts["crosses_attempted"]),
            "aerial_duels_total": aerials,
            "aerial_duels_success_rate": percentage(counts["aerial_duels_won"], aerials),
            **keeper_fields(counts, record.get("xg_faced", 0.0), minutes, scale),
            "estimated_minutes": minutes,
            "matches": record["matches"],
            "estimated_starts": record["starts"],
            "estimated_sub_apps": record["matches"] - record["starts"],
            "estimated_90s": round(minutes / 90, 2),
        })
        for field, source in PER_90_FIELDS.items():
            row[field] = round(counts[source] / minutes * 90, 2) if minutes else None

        rows.append(row)

    return rows


def build_competition(competition, workers=8):
    """Rows for one competition season, from every match StatsBomb has for it."""
    matches = fetch_json(f"matches/{competition['competition_id']}/{competition['season_id']}.json")
    records, players = {}, {}

    def load(match):
        match_id = match["match_id"]
        return fetch_json(f"events/{match_id}.json"), fetch_json(f"lineups/{match_id}.json")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for done, (events, lineups) in enumerate(pool.map(load, matches), start=1):
            add_match(records, players, events, lineups)
            if done % 50 == 0 or done == len(matches):
                print(f"  {competition['competition_name']} {competition['season_name']}: {done}/{len(matches)} matches")

    return build_rows(
        records, players,
        competition=competition["competition_name"],
        country=competition["country_name"],
        season=season_label(competition["season_name"]),
    )


def write_csv(rows, output_file=OUTPUT_FILE):
    output_file.parent.mkdir(parents=True, exist_ok=True)
    rows = sorted(rows, key=lambda row: (row["competition"], row["season"], row["team"], row["player"]))

    with open(output_file, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="Build player season statistics from StatsBomb Open Data.")
    parser.add_argument("--list", action="store_true", help="list every competition and season StatsBomb offers")
    parser.add_argument("--output", type=Path, default=OUTPUT_FILE)
    args = parser.parse_args()

    competitions = fetch_json("competitions.json")

    if args.list:
        for item in competitions:
            print(f"{item['competition_name']} | {item['season_name']} | {item['country_name']}")
        return

    wanted = set(DEFAULT_COMPETITIONS)
    selected = [item for item in competitions if (item["competition_name"], item["season_name"]) in wanted and item["competition_gender"] == "male"]

    rows = []
    for competition in selected:
        rows.extend(build_competition(competition))

    write_csv(rows, args.output)
    print(f"Wrote {len(rows)} player seasons to {args.output}")


if __name__ == "__main__":
    main()
