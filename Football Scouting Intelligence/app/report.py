"""A one-page scout report in plain words, for team managers.

Each player is ranked against players in the same position, league and season
on the metrics that matter for that position. The report turns those
percentiles into a summary sentence, strengths, things to watch out for, and a
row per metric.
"""

from app.database import SessionLocal
from app.models import Competition, Player, PlayerStatistics, PlayerStyle, Season, Team
from app.plain_language import POSITION_PLURALS, describe, rating
from app.queries import DEFAULT_MINIMUM_MINUTES, calculate_percentile, per_90

ATTACKING = [
    "goals_per_90", "shots_per_90", "box_touches_per_90", "assists_per_90",
    "chances_created_per_90", "dribbles_per_90", "ball_won_opponent_per_90", "aerial_duels_success_rate",
]

REPORT_METRICS = {
    "Striker": ATTACKING,
    "Winger": ATTACKING,
    "Attacking Midfielder": ATTACKING,
    "Midfielder": [
        "tackles_won_per_90", "interceptions_per_90", "ball_won_opponent_per_90", "pass_accuracy",
        "progressive_passes_complete_per_90", "chances_created_per_90", "assists_per_90", "dribbles_per_90",
    ],
    "Fullback": [
        "tackles_won_per_90", "interceptions_per_90", "crosses_complete_per_90", "progressive_passes_complete_per_90",
        "chances_created_per_90", "dribbles_per_90", "aerial_duels_success_rate", "pass_accuracy",
    ],
    "Centre Back": [
        "aerial_duels_success_rate", "interceptions_per_90", "clearances_per_90", "blocks_per_90",
        "tackle_success_rate", "tackles_won_per_90", "pass_accuracy", "progressive_passes_complete_per_90",
    ],
    "Goalkeeper": [
        "goals_prevented_per_90", "save_percentage", "high_balls_per_90", "sweeper_actions_per_90",
        "pass_accuracy", "passes_complete_per_90",
    ],
}

DEFAULT_METRICS = ATTACKING

# Metrics that the statistics table holds only as season totals
TOTALS_FOR_PER_90 = {
    "chances_created_per_90": "chances_created",
    "clearances_per_90": "clearances",
    "blocks_per_90": "blocks",
}

# These match the colours of the bars on the report: green from 75, orange below 45
STRENGTH_FLOOR = 75
WEAKNESS_CEILING = 45
WEAK_SPOT = 25


def metric_value(statistics, metric):
    if metric in TOTALS_FOR_PER_90:
        return per_90(statistics, TOTALS_FOR_PER_90[metric])
    return getattr(statistics, metric)


def strengths(ratings, peers, limit=3):
    best = sorted((item for item in ratings if (item["percentile"] or 0) >= STRENGTH_FLOOR), key=lambda item: -item["percentile"])
    return [f"{item['label']}: top {max(1, round(100 - item['percentile']))}% of {peers}." for item in best[:limit]]


def weakness(item, peers):
    """'Blocking shots: bottom 10% of centre-backs.' or 'Blocking shots: below average for centre-backs.'"""
    if item["percentile"] < WEAK_SPOT:
        return f"{item['label']}: bottom {max(1, round(item['percentile']))}% of {peers}."
    return f"{item['label']}: below average for {peers}."


def watch_outs(ratings, peers, statistics, limit=3):
    worst = sorted(
        (item for item in ratings if item["percentile"] is not None and item["percentile"] < WEAKNESS_CEILING),
        key=lambda item: item["percentile"],
    )
    items = [weakness(item, peers) for item in worst[:limit]]

    starts, games = statistics.estimated_starts, statistics.matches
    if starts is not None and games and starts / games < 0.75:
        items.append(f"Started {starts} of {games} games, so check their fitness or role.")
    return items


def summary(name, position, ratings):
    rated = [item for item in ratings if item["percentile"] is not None]
    role = POSITION_PLURALS.get(position, "players")[:-1]
    if not rated:
        return f"{name} has not played enough to be ranked against other {POSITION_PLURALS.get(position, 'players')} yet."

    best = max(rated, key=lambda item: item["percentile"])
    worst = min(rated, key=lambda item: item["percentile"])
    sentence = f"A {role} whose biggest strength is {best['label'].lower()} ({best['band'].lower()})"
    if worst["percentile"] < WEAK_SPOT:
        sentence += f", but {worst['label'].lower()} is a weak spot"
    return sentence + "."


def style_for(session, statistics_id):
    """The player's playing style from the clustering model, or None (too few minutes, or not trained yet)."""
    from app.styles import describe_style  # app.styles uses this module, so import it here

    return describe_style(session.query(PlayerStyle).filter_by(statistics_id=statistics_id).first())


def get_scout_report(player_name, session_factory=SessionLocal):
    with session_factory() as session:
        result = (
            session.query(Player, PlayerStatistics, Team, Competition, Season)
            .join(PlayerStatistics, Player.id == PlayerStatistics.player_id)
            .join(Team, PlayerStatistics.team_id == Team.id)
            .join(Competition, PlayerStatistics.competition_id == Competition.id)
            .join(Season, PlayerStatistics.season_id == Season.id)
            .filter(Player.name.ilike(player_name))
            # A player with several records is reported on the one where they played most
            .order_by(PlayerStatistics.estimated_minutes.desc().nullslast(), PlayerStatistics.id.asc())
            .first()
        )

        if not result:
            return None

        player, stats, team, competition, season = result
        position = stats.position or player.position

        others = (
            session.query(PlayerStatistics)
            .filter(
                PlayerStatistics.position == position,
                PlayerStatistics.competition_id == competition.id,
                PlayerStatistics.season_id == season.id,
                PlayerStatistics.id != stats.id,
                PlayerStatistics.estimated_minutes >= DEFAULT_MINIMUM_MINUTES,
            )
            .all()
        )
        population = others + [stats]

        metrics = REPORT_METRICS.get(position, DEFAULT_METRICS)
        percentiles = {
            metric: calculate_percentile(metric_value(stats, metric), [metric_value(peer, metric) for peer in population])
            for metric in metrics
        }

        peers = POSITION_PLURALS.get(position, "players")
        described = describe(stats, competition.name, percentiles, peers)
        ratings = [rating(metric, value) for metric, value in percentiles.items()]
        qualified = (stats.estimated_minutes or 0) >= DEFAULT_MINIMUM_MINUTES

        return {
            "name": player.name,
            "nationality": player.nationality,
            "position": position,
            "team": team.name,
            "competition": competition.name,
            "country": competition.country,
            "season": season.name,
            "games": stats.matches,
            "starts": stats.estimated_starts,
            "minutes": stats.estimated_minutes,
            "peers": peers,
            "peer_count": len(population),
            "minimum_minutes": DEFAULT_MINIMUM_MINUTES,
            "qualified": qualified,
            "summary": summary(player.name, position, ratings),
            "headline": described["headline"],
            "facts": described["facts"],
            "strengths": strengths(ratings, peers),
            "watch_outs": watch_outs(ratings, peers, stats),
            "ratings": ratings,
            "style": style_for(session, stats.id),
        }
