"""Find candidates for a squad gap, such as a goal-scoring forward.

Each role names the positions it draws from and the per-90 metrics that matter
for it, with weights. A candidate's score is the weighted average of their
percentiles on those metrics, ranked against the other candidates for the role
in the same league and season. Scoring within each league keeps a player from a
league with more goals from looking better just because of the league.
"""

from app.database import SessionLocal
from app.models import Competition, HiddenGem, Player, PlayerStatistics, PlayerStyle, Season, Team
from app.plain_language import describe, peers_for
from app.queries import calculate_percentile, per_90
from app.styles import describe_style

SCOUTING_MINIMUM_MINUTES = 900

# role: (label, positions, {metric: weight})
ROLES = {
    "goalscorer": (
        "Goal-scoring forward",
        ("Striker", "Winger", "Attacking Midfielder"),
        {"goals_per_90": 0.5, "shots_per_90": 0.25, "box_touches_per_90": 0.25},
    ),
    "creator": (
        "Creative attacker",
        ("Attacking Midfielder", "Winger", "Striker", "Midfielder"),
        {"assists_per_90": 0.3, "chances_created_per_90": 0.35, "dribbles_per_90": 0.15, "progressive_passes_complete_per_90": 0.2},
    ),
    "ball_winner": (
        "Ball-winning midfielder",
        ("Midfielder",),
        {"tackles_won_per_90": 0.35, "interceptions_per_90": 0.35, "ball_won_opponent_per_90": 0.15, "pass_accuracy": 0.15},
    ),
    "progressor": (
        "Ball progressor",
        ("Midfielder", "Centre Back", "Fullback", "Attacking Midfielder"),
        {"progressive_passes_complete_per_90": 0.5, "passes_complete_per_90": 0.2, "pass_accuracy": 0.15, "dribbles_per_90": 0.15},
    ),
    "crosser": (
        "Crosser",
        ("Fullback", "Winger"),
        {"crosses_complete_per_90": 0.45, "cross_accuracy": 0.25, "chances_created_per_90": 0.2, "assists_per_90": 0.1},
    ),
    "tackler": (
        "Tackler",
        ("Midfielder", "Fullback", "Centre Back"),
        {"tackles_won_per_90": 0.45, "tackle_success_rate": 0.35, "interceptions_per_90": 0.2},
    ),
    "target_man": (
        "Target man",
        ("Striker",),
        {"aerial_duels_success_rate": 0.5, "box_touches_per_90": 0.25, "goals_per_90": 0.25},
    ),
    "ball_keeper": (
        "Calm passer",
        ("Midfielder", "Attacking Midfielder"),
        {"pass_accuracy": 0.45, "passes_complete_per_90": 0.35, "progressive_passes_complete_per_90": 0.2},
    ),
    "centre_back": (
        "Defensive centre back",
        ("Centre Back",),
        {"aerial_duels_success_rate": 0.3, "interceptions_per_90": 0.25, "clearances_per_90": 0.25, "tackle_success_rate": 0.2},
    ),
    "goalkeeper": (
        "Goalkeeper",
        ("Goalkeeper",),
        {"goals_prevented_per_90": 0.35, "save_percentage": 0.35, "high_balls_per_90": 0.15, "sweeper_actions_per_90": 0.15},
    ),
}

# Metrics that the statistics table holds only as season totals
COMPUTED_PER_90 = {
    "chances_created_per_90": "chances_created",
    "clearances_per_90": "clearances",
}


def metric_value(statistics, metric):
    if metric in COMPUTED_PER_90:
        return per_90(statistics, COMPUTED_PER_90[metric])
    return getattr(statistics, metric)


def list_roles():
    return [
        {"role": key, "label": label, "positions": list(positions), "metrics": list(weights)}
        for key, (label, positions, weights) in ROLES.items()
    ]


def find_candidates(
    role,
    competition=None,
    season=None,
    exclude_competition=None,
    nationality=None,
    position=None,
    minimum_minutes=SCOUTING_MINIMUM_MINUTES,
    limit=20,
    hidden_gems=False,
    session_factory=SessionLocal,
):
    """Players ranked for a role. hidden_gems keeps only the ones app/gems.py found, best first."""
    if role not in ROLES:
        raise ValueError(f"Unknown role. Choose one of: {', '.join(ROLES)}.")

    if limit < 1:
        raise ValueError("Limit must be at least 1.")

    label, positions, weights = ROLES[role]

    # A position narrows the role's pool, e.g. only wingers for a creator search from the pitch view
    if position:
        if position not in positions:
            raise ValueError(f"{label} searches cover {', '.join(positions)}, not {position}.")
        positions = (position,)

    with session_factory() as session:
        query = (
            session.query(Player, PlayerStatistics, Team, Competition, Season)
            .join(PlayerStatistics, Player.id == PlayerStatistics.player_id)
            .join(Team, PlayerStatistics.team_id == Team.id)
            .join(Competition, PlayerStatistics.competition_id == Competition.id)
            .join(Season, PlayerStatistics.season_id == Season.id)
            .filter(PlayerStatistics.position.in_(positions))
            .filter(PlayerStatistics.estimated_minutes >= minimum_minutes)
        )

        rows = query.all()

        # Percentiles are worked out within each league and season, over every qualified candidate
        pools = {}
        for row in rows:
            pools.setdefault((row[3].id, row[4].id), []).append(row)

        candidates = []
        for pool in pools.values():
            values = {metric: [metric_value(stats, metric) for _, stats, *_ in pool] for metric in weights}

            for player, stats, team, competition_row, season_row in pool:
                if competition and competition_row.name.lower() != competition.lower():
                    continue
                if season and season_row.name.lower() != season.lower():
                    continue
                if exclude_competition and competition_row.name.lower() == exclude_competition.lower():
                    continue
                if nationality and (player.nationality or "").lower() != nationality.lower():
                    continue

                percentiles = {metric: calculate_percentile(metric_value(stats, metric), values[metric]) for metric in weights}
                scored = {metric: weight for metric, weight in weights.items() if percentiles[metric] is not None}
                if not scored:
                    continue

                total_weight = sum(scored.values())
                score = sum(percentiles[metric] * weight for metric, weight in scored.items()) / total_weight

                candidates.append({
                    "statistics_id": stats.id,
                    "name": player.name,
                    "nationality": player.nationality,
                    "position": stats.position,
                    "team": team.name,
                    "competition": competition_row.name,
                    "country": competition_row.country,
                    "season": season_row.name,
                    "minutes": stats.estimated_minutes,
                    "score": round(score, 1),
                    "metrics": {metric: metric_value(stats, metric) for metric in weights},
                    "percentiles": percentiles,
                    "goals": stats.goals,
                    "assists": stats.assists,
                    "matches": stats.matches,
                    **describe(stats, competition_row.name, percentiles, peers_for(positions)),
                })

        gems = {gem.statistics_id: gem for gem in session.query(HiddenGem).filter(HiddenGem.role == role)}
        for item in candidates:
            gem = gems.get(item["statistics_id"])
            item["hidden_gem"] = {"score": gem.score, "reason": gem.reason} if gem else None
        if hidden_gems:
            candidates = [item for item in candidates if item["hidden_gem"]]
            candidates.sort(key=lambda item: (-item["hidden_gem"]["score"], item["name"]))
        else:
            candidates.sort(key=lambda item: (-item["score"], item["name"]))
        shown = candidates[:limit]
        styles = {
            row.statistics_id: row
            for row in session.query(PlayerStyle).filter(PlayerStyle.statistics_id.in_([item["statistics_id"] for item in shown]))
        }
        for item in shown:
            item["style"] = describe_style(styles.get(item.pop("statistics_id")))

        return {
            "role": role,
            "label": label,
            "positions": list(positions),
            "minimum_minutes": minimum_minutes,
            "total": len(candidates),
            "candidates": shown,
        }
