import argparse
from pathlib import Path

import pandas as pd

from app.database import SessionLocal
from app.models import Player, Team, Competition, Season, PlayerStatistics
from app.statsbomb import OUTPUT_FILE as DATA_FILE, STAT_FIELDS

INTEGER_FIELDS = {
    "passes_complete", "passes_incomplete",
    "goals", "assists", "shots",
    "fouls_committed", "yellow_cards", "red_cards",
    "tackles_won", "tackles_lost", "total_tackles",
    "interceptions", "clearances", "blocks",
    "crosses_attempted", "crosses_complete",
    "ball_won_opponent_half", "ball_won_own_half",
    "ball_lost_own_half", "ball_lost_opponent_half",
    "dribbles", "box_carries", "box_touches",
    "progressive_passes_complete",
    "progressive_passes_incomplete",
    "matches", "estimated_starts", "estimated_sub_apps",
    "chances_created", "key_passes",
    "aerial_duels_won", "aerial_duels_total",
    "saves", "goals_conceded", "shots_on_target_faced", "claims", "punches", "sweeper_actions",
}

PERCENTAGE_FIELDS = {
    "pass_accuracy",
    "tackle_success_rate",
    "cross_accuracy",
    "aerial_duels_success_rate",
    "save_percentage",
}

NON_NEGATIVE_FIELDS = INTEGER_FIELDS | {
    "pass_accuracy", "tackle_success_rate", "cross_accuracy",
    "aerial_duels_success_rate",
    "tackles_won_per_90", "tackles_lost_per_90",
    "interceptions_per_90", "crosses_attempted_per_90",
    "crosses_complete_per_90", "passes_complete_per_90",
    "passes_incomplete_per_90", "goals_per_90", "assists_per_90",
    "shots_per_90", "fouls_committed_per_90",
    "ball_won_opponent_per_90", "ball_won_own_per_90",
    "ball_lost_own_per_90", "ball_lost_opponent_per_90",
    "dribbles_per_90", "box_carries_per_90", "box_touches_per_90",
    "progressive_passes_complete_per_90",
    "progressive_passes_incomplete_per_90",
    "estimated_minutes", "estimated_90s",
    "save_percentage", "xg_on_target_faced", "high_balls_per_90", "sweeper_actions_per_90",
}



def validate_player_statistics(stats_data, player_name):
    errors = []

    for field in NON_NEGATIVE_FIELDS - PERCENTAGE_FIELDS:
        value = stats_data.get(field)

        if value is not None and value < 0:
            errors.append(f"{field} cannot be negative: {value}")

    for field in PERCENTAGE_FIELDS:
        value = stats_data.get(field)

        if value is not None and not 0 <= value <= 100:
            errors.append(f"{field} must be between 0 and 100: {value}")

    if stats_data.get("crosses_complete") is not None and stats_data.get("crosses_attempted") is not None and stats_data["crosses_complete"] > stats_data["crosses_attempted"]:
        errors.append("Crosses complete cannot exceed crosses attempted")

    if stats_data.get("aerial_duels_won") is not None and stats_data.get("aerial_duels_total") is not None and stats_data["aerial_duels_won"] > stats_data["aerial_duels_total"]:
        errors.append("Aerial duels won cannot exceed total aerial duels")

    if stats_data.get("estimated_starts") is not None and stats_data.get("matches") is not None and stats_data["estimated_starts"] > stats_data["matches"]:
        errors.append("Estimated starts cannot exceed matches")

    if stats_data.get("estimated_sub_apps") is not None and stats_data.get("matches") is not None and stats_data["estimated_sub_apps"] > stats_data["matches"]:
        errors.append("Estimated substitute appearances cannot exceed matches")

    if errors:
        print(f"\nValidation errors for {player_name}:")
        for error in errors:
            print(f" - {error}")

    return errors



def convert_value(field, value):
    if pd.isna(value):
        return None

    if field in INTEGER_FIELDS:
        numeric_value = float(value)

        if not numeric_value.is_integer():
            raise ValueError(f"{field} must be a whole number: {value}")

        return int(numeric_value)

    return float(value)


def text_value(value):
    return None if pd.isna(value) else str(value)


def get_or_create(session, cache, model, key, lookup, **values):
    """Find a reference record by its lookup fields, creating it on first use."""
    if key not in cache:
        record = session.query(model).filter_by(**lookup).first()
        if record is None:
            record = model(**lookup, **values)
            session.add(record)
            session.flush()
        cache[key] = record
    return cache[key]


def clear_player_data(session):
    for model in (PlayerStatistics, Player, Team, Competition, Season):
        session.query(model).delete()


def update_main_positions(session):
    """Set each player's main position to the one from their record with the most minutes."""
    best = {}
    for statistics in session.query(PlayerStatistics).filter(PlayerStatistics.position.isnot(None)):
        minutes = statistics.estimated_minutes or 0
        if statistics.player_id not in best or minutes > best[statistics.player_id][0]:
            best[statistics.player_id] = (minutes, statistics.position)

    for player in session.query(Player):
        if player.id in best:
            player.position = best[player.id][1]


def import_player_statistics(data_file=DATA_FILE, replace=False, session_factory=SessionLocal):
    """Load a processed season-statistics CSV (see app/statsbomb.py) into the database.

    Re-running updates existing records instead of duplicating them. replace=True
    first deletes every player, team, competition, season and statistics record.
    """
    df = pd.read_csv(data_file)
    valid_records = 0
    invalid_records = 0
    caches = {"competition": {}, "season": {}, "team": {}, "player": {}}

    print(f"Loaded {len(df)} rows from {data_file}")

    with session_factory.begin() as session:
        if replace:
            clear_player_data(session)
            session.flush()

        for _, row in df.iterrows():
            country = text_value(row["country"])
            competition = get_or_create(session, caches["competition"], Competition, (row["competition"], country), {"name": row["competition"], "country": country})
            season = get_or_create(session, caches["season"], Season, str(row["season"]), {"name": str(row["season"])})
            team = get_or_create(session, caches["team"], Team, row["team_external_id"], {"external_id": row["team_external_id"]}, name=row["team"])

            player = get_or_create(session, caches["player"], Player, row["player_external_id"], {"external_id": row["player_external_id"]}, name=row["player"])
            player.name = row["player"]
            player.nationality = text_value(row["nationality"])

            stats_data = {field: convert_value(field, row[field]) for field in STAT_FIELDS}
            stats_data["position"] = text_value(row["position"])

            if validate_player_statistics(stats_data, row["player"]):
                invalid_records += 1
                continue

            valid_records += 1

            statistics = session.query(PlayerStatistics).filter_by(player_id=player.id, team_id=team.id, competition_id=competition.id, season_id=season.id).first()

            if statistics:
                for field, value in stats_data.items():
                    setattr(statistics, field, value)
            else:
                session.add(PlayerStatistics(player_id=player.id, team_id=team.id, competition_id=competition.id, season_id=season.id, **stats_data))

        session.flush()
        update_main_positions(session)

    with session_factory() as session:
        total_records = session.query(PlayerStatistics).count()

    print(f"Valid records: {valid_records}")
    print(f"Invalid records skipped: {invalid_records}")
    print(f"Total statistics records: {total_records}")

    return valid_records, invalid_records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import player season statistics into the database.")
    parser.add_argument("--file", type=Path, default=DATA_FILE)
    parser.add_argument("--replace", action="store_true", help="delete all existing player data first")
    args = parser.parse_args()

    import_player_statistics(args.file, replace=args.replace)
