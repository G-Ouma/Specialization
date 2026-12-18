from sqlalchemy import func
from app.database import SessionLocal
from app.models import Player, PlayerStatistics, Team, Competition, Season
from app.text import search_key


# Per-90 and percentage figures are unreliable over small samples, so rankings
# and percentiles only count players with at least this many minutes (five full matches).
DEFAULT_MINIMUM_MINUTES = 450


def player_rows(session):
    """Each player's statistics record with its team, competition and season."""
    return (
        session.query(Player, PlayerStatistics, Team, Competition, Season)
        .join(PlayerStatistics, Player.id == PlayerStatistics.player_id)
        .join(Team, PlayerStatistics.team_id == Team.id)
        .join(Competition, PlayerStatistics.competition_id == Competition.id)
        .join(Season, PlayerStatistics.season_id == Season.id)
    )


def apply_player_filters(query, name=None, position=None, minimum_goals=None, minimum_assists=None, competition=None, season=None):
    if name:
        query = query.filter(Player.search_name.contains(search_key(name), autoescape=True))

    if position:
        # The position played that season, not the player's main position
        query = query.filter(PlayerStatistics.position.ilike(position))

    if minimum_goals is not None:
        query = query.filter(PlayerStatistics.goals >= minimum_goals)

    if minimum_assists is not None:
        query = query.filter(PlayerStatistics.assists >= minimum_assists)

    if competition:
        query = query.filter(Competition.name.ilike(competition))

    if season:
        query = query.filter(Season.name.ilike(season))

    return query


def search_players(
    name=None,
    position=None,
    minimum_goals=None,
    minimum_assists=None,
    competition=None,
    season=None,
    skip=0,
    limit=10,
    session_factory=SessionLocal
):
    with session_factory() as session:
        query = apply_player_filters(player_rows(session), name, position, minimum_goals, minimum_assists, competition, season)

        return (
            query
            .order_by(PlayerStatistics.goals.desc(), Player.name.asc(), PlayerStatistics.id.asc())
            .offset(skip)
            .limit(limit)
            .all()
        )


def count_players(
    name=None,
    position=None,
    minimum_goals=None,
    minimum_assists=None,
    competition=None,
    season=None,
    session_factory=SessionLocal
):
    with session_factory() as session:
        query = apply_player_filters(player_rows(session), name, position, minimum_goals, minimum_assists, competition, season)

        return query.count()


def get_competitions(session_factory=SessionLocal):
    """Every competition and season that has player data, with how many player records each holds."""
    with session_factory() as session:
        rows = (
            session.query(Competition.name, Competition.country, Season.name, func.count(PlayerStatistics.id))
            .join(PlayerStatistics, PlayerStatistics.competition_id == Competition.id)
            .join(Season, PlayerStatistics.season_id == Season.id)
            .group_by(Competition.name, Competition.country, Season.name)
            .order_by(Competition.name, Season.name.desc())
            .all()
        )

        return [
            {"competition": name, "country": country, "season": season, "players": players}
            for name, country, season, players in rows
        ]


def get_dashboard_stats(session_factory=SessionLocal):
    with session_factory() as session:
        total_players = session.query(Player).count()

        top_goals = (session.query(PlayerStatistics.goals).order_by(PlayerStatistics.goals.desc()).first())

        total_positions = (session.query(func.count(func.distinct(Player.position))).filter(Player.position.isnot(None)).scalar())

        total_competitions = (
            session.query(PlayerStatistics.competition_id, PlayerStatistics.season_id)
            .distinct()
            .count()
        )

        return {
            "total_players": total_players,
            "top_goals": top_goals[0] if top_goals and top_goals[0] is not None else 0,
            "total_positions": total_positions,
            "total_competitions": total_competitions
        }


def find_player(session, player_name):
    matches = session.query(Player).filter(Player.search_name.contains(search_key(player_name), autoescape=True)).all()

    if not matches:
        raise ValueError(f"No player found matching '{player_name}'")

    if len(matches) > 1:
        raise ValueError(f"Multiple players match '{player_name}'. Please provide a more specific name.")

    return matches[0]


def get_player_statistics(session, player_id, competition=None, season=None, team=None):
    query = (
        session.query(PlayerStatistics)
        .filter(PlayerStatistics.player_id == player_id)
    )

    if competition:
        query = query.join(Competition).filter(Competition.name.ilike(competition))

    if season:
        query = query.join(Season).filter(Season.name.ilike(season))

    if team:
        query = query.join(Team).filter(Team.name.ilike(team))

    return query.all()


def aggregate_player_statistics(records):
    excluded_fields = {"id", "player_id", "team_id", "competition_id", "season_id", "position", "pass_accuracy", "tackle_success_rate", "cross_accuracy", "aerial_duels_success_rate", "estimated_90s"}

    statistics = {}

    for column in PlayerStatistics.__table__.columns:
        field = column.name

        if field in excluded_fields or field.endswith("_per_90"):
            continue

        values = [getattr(record, field) for record in records if getattr(record, field) is not None]
        statistics[field] = sum(values) if values else None

    # Recalculate percentage metrics using combined totals
    percentage_fields = {
        "pass_accuracy": ("passes_complete", "passes_incomplete", "sum"),
        "tackle_success_rate": ("tackles_won", "total_tackles", "direct"),
        "cross_accuracy": ("crosses_complete", "crosses_attempted", "direct"),
        "aerial_duels_success_rate": ("aerial_duels_won", "aerial_duels_total", "direct")
    }

    for field, (numerator, denominator, method) in percentage_fields.items():
        first_value = statistics.get(numerator)
        second_value = statistics.get(denominator)

        if first_value is None or second_value is None:
            statistics[field] = None
        else:
            total = first_value + second_value if method == "sum" else second_value
            statistics[field] = round(first_value / total * 100, 2) if total else None

    # Recalculate per-90 metrics using combined minutes
    per_90_fields = {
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
        "progressive_passes_incomplete_per_90": "progressive_passes_incomplete"
    }

    minutes = statistics.get("estimated_minutes")

    for field, total_field in per_90_fields.items():
        total = statistics.get(total_field)
        statistics[field] = round(total / minutes * 90, 2) if total is not None and minutes else None

    statistics["estimated_90s"] = round(minutes / 90, 2) if minutes else None

    return statistics


def calculate_percentile(value, population):
    if value is None:
        return None

    valid_values = [float(item) for item in population if item is not None]

    if len(valid_values) < 2:
        return None

    lower_count = sum(item < float(value) for item in valid_values)
    equal_count = sum(item == float(value) for item in valid_values)

    return round((lower_count + (equal_count - 1) / 2) / (len(valid_values) - 1) * 100, 2)


def is_qualified(statistics, minimum_minutes=DEFAULT_MINIMUM_MINUTES):
    minutes = statistics.get("estimated_minutes")
    return minutes is not None and minutes >= minimum_minutes


def get_positional_population(session, position, competition=None, season=None, minimum_minutes=DEFAULT_MINIMUM_MINUTES, scope=None):
    """Qualified players in a position. scope, a set of (competition_id, season_id), limits it to those leagues."""
    query = (
        session.query(Player, PlayerStatistics)
        .join(PlayerStatistics)
        .filter(PlayerStatistics.position == position)
    )
    if competition:
        query = query.join(Competition).filter(Competition.name.ilike(competition))
    if season:
        query = query.join(Season).filter(Season.name.ilike(season))
    records = [
        (player, record) for player, record in query.all()
        if scope is None or (record.competition_id, record.season_id) in scope
    ]
    player_records = {}
    for player, record in records:
        player_records.setdefault(player.id, {"player": player, "records": []})["records"].append(record)
    population = []
    for player_id, data in player_records.items():
        statistics = aggregate_player_statistics(data["records"])
        if is_qualified(statistics, minimum_minutes):
            population.append({"player_id": player_id, "statistics": statistics})
    return population


PERFORMANCE_METRICS = {
    "goals_per_90": ("goals_per_90", "higher", False),
    "shots_per_90": ("shots_per_90", "higher", False),
    "assists_per_90": ("assists_per_90", "higher", False),
    "chances_created_per_90": ("chances_created", "higher", True),
    "key_passes_per_90": ("key_passes", "higher", True),
    "dribbles_per_90": ("dribbles_per_90", "higher", False),
    "box_carries_per_90": ("box_carries_per_90", "higher", False),
    "box_touches_per_90": ("box_touches_per_90", "higher", False),
    "pass_accuracy": ("pass_accuracy", "higher", False),
    "passes_complete_per_90": ("passes_complete_per_90", "higher", False),
    "progressive_passes_complete_per_90": ("progressive_passes_complete_per_90", "higher", False),
    "tackles_won_per_90": ("tackles_won_per_90", "higher", False),
    "interceptions_per_90": ("interceptions_per_90", "higher", False),
    "clearances_per_90": ("clearances", "higher", True),
    "blocks_per_90": ("blocks", "higher", True),
    "tackle_success_rate": ("tackle_success_rate", "higher", False),
    "aerial_duels_success_rate": ("aerial_duels_success_rate", "higher", False),
    "ball_won_own_per_90": ("ball_won_own_per_90", "higher", False),
    "ball_won_opponent_per_90": ("ball_won_opponent_per_90", "higher", False),
    "tackles_lost_per_90": ("tackles_lost_per_90", "lower", False),
    "fouls_committed_per_90": ("fouls_committed_per_90", "lower", False),
    "ball_lost_own_per_90": ("ball_lost_own_per_90", "lower", False),
    "ball_lost_opponent_per_90": ("ball_lost_opponent_per_90", "lower", False)
}


def calculate_player_percentiles(session, player, competition=None, season=None, team=None, minimum_minutes=DEFAULT_MINIMUM_MINUTES):
    player_records = get_player_statistics(session, player.id, competition, season, team)
    if not player_records:
        raise ValueError(f"No statistics found for {player.name} with the selected filters.")
    player_statistics = aggregate_player_statistics(player_records)

    # With no league chosen, compare the player with peers in the leagues and seasons they played in
    scope = None if competition or season else {(record.competition_id, record.season_id) for record in player_records}

    # Compare against qualified peers, always including the player's own figures
    population = [
        item for item in get_positional_population(session, player.position, competition, season, minimum_minutes, scope)
        if item["player_id"] != player.id
    ]
    population.append({"player_id": player.id, "statistics": player_statistics})

    def get_metric_value(statistics, metric):
        source, direction, convert_to_per90 = PERFORMANCE_METRICS[metric]
        value = statistics.get(source)
        if value is None:
            return None
        if convert_to_per90:
            minutes = statistics.get("estimated_minutes")
            return round(value / minutes * 90, 2) if minutes else None
        return value

    percentiles = {}
    for metric, (_, direction, _) in PERFORMANCE_METRICS.items():
        player_value = get_metric_value(player_statistics, metric)
        population_values = [get_metric_value(item["statistics"], metric) for item in population]
        percentile = calculate_percentile(player_value, population_values)
        percentiles[metric] = round(100 - percentile, 2) if percentile is not None and direction == "lower" else percentile

    return percentiles


def compare_players(player_name_1, player_name_2, mode="combined", comparison_type="same-position", competition=None, season=None, team=None, session_factory=SessionLocal):
    if mode not in ("single", "combined"):
        raise ValueError("Invalid comparison mode. Choose 'single' or 'combined'.")

    if comparison_type not in ("same-position", "cross-position"):
        raise ValueError("Invalid comparison type. Choose 'same-position' or 'cross-position'.")

    if mode == "single" and (not competition or not season):
        raise ValueError("Single comparison mode requires both competition and season.")

    with session_factory() as session:
        player_1 = find_player(session, player_name_1)
        player_2 = find_player(session, player_name_2)

        if player_1.id == player_2.id:
            raise ValueError("Please select two different players.")

        if comparison_type == "same-position" and player_1.position != player_2.position:
            raise ValueError("Same-position comparison requires both players to play in the same position.")

        statistics_1 = get_player_statistics(session, player_1.id, competition, season, team)
        statistics_2 = get_player_statistics(session, player_2.id, competition, season, team)

        if not statistics_1:
            raise ValueError(f"No statistics found for {player_1.name} with the selected filters.")

        if not statistics_2:
            raise ValueError(f"No statistics found for {player_2.name} with the selected filters.")

        return [
            (player_1, aggregate_player_statistics(statistics_1)),
            (player_2, aggregate_player_statistics(statistics_2))
        ]


LEADERBOARD_STATISTICS = {
    "goals",
    "assists",
    "goals_per_90",
    "assists_per_90",
    "pass_accuracy",
    "interceptions",
    "tackles_won",
}

# Rates need a minimum sample; totals already reward playing time
RATE_STATISTICS = {"goals_per_90", "assists_per_90", "pass_accuracy"}


def get_player_leaderboard(statistic="goals", limit=10, position=None, minimum_minutes=None, competition=None, season=None, session_factory=SessionLocal):
    if statistic not in LEADERBOARD_STATISTICS:
        raise ValueError("Invalid statistic selected.")

    if limit < 1:
        raise ValueError("Limit must be at least 1.")

    if minimum_minutes is None:
        minimum_minutes = DEFAULT_MINIMUM_MINUTES if statistic in RATE_STATISTICS else 0

    with session_factory() as session:
        query = apply_player_filters(player_rows(session), position=position, competition=competition, season=season)
        query = query.filter(getattr(PlayerStatistics, statistic).isnot(None))

        if minimum_minutes > 0:
            query = query.filter(PlayerStatistics.estimated_minutes >= minimum_minutes)

        return (
            query
            .order_by(getattr(PlayerStatistics, statistic).desc(), Player.name.asc(), PlayerStatistics.id.asc())
            .limit(limit)
            .all()
        )


def per_90(statistics, field):
    value = getattr(statistics, field)
    minutes = statistics.estimated_minutes
    return round(value / minutes * 90, 2) if value is not None and minutes else None


# Profile ranks compare rates, so a player is not ranked down for playing fewer minutes
PROFILE_RANK_METRICS = {
    "goals_rank": "goals_per_90",
    "assists_rank": "assists_per_90",
    "passing_accuracy_rank": "pass_accuracy",
    "tackles_won_rank": "tackles_won_per_90",
    "interceptions_rank": "interceptions_per_90",
    "chances_created_rank": "chances_created",
    "dribbles_rank": "dribbles_per_90",
    "aerial_duels_won_rank": "aerial_duels_won",
}

COMPUTED_PER_90 = {"chances_created", "aerial_duels_won"}


def rank_among(stats, peers, metric):
    """Rank (1 = best) and how many peers have a value. Missing values are left out, not treated as 0."""
    def value_of(record):
        return per_90(record, metric) if metric in COMPUTED_PER_90 else getattr(record, metric)

    values = [value for value in (value_of(peer) for peer in peers) if value is not None]
    own_value = value_of(stats)

    if own_value is None:
        return None, len(values)

    return 1 + sum(value > own_value for value in values), len(values)


def get_player_profile(player_name, session_factory=SessionLocal):
    with session_factory() as session:
        result = (
            session.query(Player, PlayerStatistics, Team, Competition, Season)
            .join(PlayerStatistics, Player.id == PlayerStatistics.player_id)
            .join(Team, PlayerStatistics.team_id == Team.id)
            .join(Competition, PlayerStatistics.competition_id == Competition.id)
            .join(Season, PlayerStatistics.season_id == Season.id)
            .filter(Player.name.ilike(player_name))
            # A player with several records is profiled on the one where they played most
            .order_by(PlayerStatistics.estimated_minutes.desc().nullslast(), PlayerStatistics.id.asc())
            .first()
        )

        if not result:
            return None

        player, stats, team, competition, season = result

        positional_players = (
            session.query(Player, PlayerStatistics)
            .join(PlayerStatistics, Player.id == PlayerStatistics.player_id)
            .filter(
                PlayerStatistics.position == stats.position,
                PlayerStatistics.competition_id == competition.id,
                PlayerStatistics.season_id == season.id,
                PlayerStatistics.player_id != player.id,
                PlayerStatistics.estimated_minutes >= DEFAULT_MINIMUM_MINUTES
            )
            .all()
        )

        peers = [other_stats for _, other_stats in positional_players] + [stats]
        positional_ranking = {
            "players_in_position": len(peers),
            "minimum_minutes": DEFAULT_MINIMUM_MINUTES,
            "qualified": (stats.estimated_minutes or 0) >= DEFAULT_MINIMUM_MINUTES,
        }

        for rank_name, metric in PROFILE_RANK_METRICS.items():
            rank, total = rank_among(stats, peers, metric)
            positional_ranking[rank_name] = rank
            positional_ranking[rank_name.replace("_rank", "_total")] = total

        statistics = {
            column.name: getattr(stats, column.name)
            for column in PlayerStatistics.__table__.columns
            if column.name not in {
                "id",
                "player_id",
                "team_id",
                "competition_id",
                "season_id",
                "position"
            }
        }

        for field in ("chances_created", "key_passes", "aerial_duels_won"):
            statistics[f"{field}_per_90"] = per_90(stats, field)

        return {
            "name": player.name,
            "position": stats.position or player.position,
            "team": team.name,
            "competition": competition.name,
            "season": season.name,
            "positional_ranking": positional_ranking,
            "statistics": statistics
        }


def suggest_players(query, limit=8, session_factory=SessionLocal):
    """Names for a type-ahead box: names starting with the text first, then other matches, most minutes first."""
    key = search_key(query or "")
    if len(key) < 2:
        return []

    with session_factory() as session:
        rows = (
            player_rows(session)
            .filter(Player.search_name.contains(key, autoescape=True))
            .order_by(
                Player.search_name.startswith(key, autoescape=True).desc(),
                PlayerStatistics.estimated_minutes.desc().nullslast(),
                Player.name.asc(),
            )
            .limit(limit * 3)
            .all()
        )

        suggestions, seen = [], set()
        for player, statistics, team, competition, season in rows:
            if player.id in seen:
                continue
            seen.add(player.id)
            suggestions.append({
                "name": player.name,
                "position": statistics.position or player.position,
                "team": team.name,
                "competition": competition.name,
                "season": season.name,
            })
            if len(suggestions) == limit:
                break
        return suggestions
