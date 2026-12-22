"""Find players with a similar style to a given player, across every league.

Each player gets a profile: their percentile on the stats that describe playing
style (app/styles.py), ranked against their position group (strikers, wingers and
attacking midfielders together, for example) in the same league and season. Two
profiles are compared stat by stat; the closer the percentiles, the more similar
the players. Because each player is ranked within their own league, a striker in a
weaker league can still match one in a stronger league on style, which is what a
recruiter looking for a cheaper alternative wants.

app/similarity_check.py measures how well this works.
"""

import math

from app.database import SessionLocal
from app.models import Competition, Player, PlayerStatistics, PlayerStyle, Season, Team
from app.plain_language import METRIC_LABELS, band, count
from app.queries import DEFAULT_MINIMUM_MINUTES, calculate_percentile
from app.report import metric_value
from app.styles import GROUPS, describe_style, group_for

SIMILAR_MINIMUM_MINUTES = 900

SHARED_STRENGTH = 75
CLEAR_DIFFERENCE = 25


def season_record(stats):
    """One line on the season: goals and assists, or saves and goals let in for a keeper."""
    games = count(stats.matches or 0, 'game')
    if stats.position == "Goalkeeper":
        return f"{count(stats.saves or 0, 'save')} and {count(stats.goals_conceded or 0, 'goal')} let in over {games}"
    return f"{count(stats.goals or 0, 'goal')} and {count(stats.assists or 0, 'assist')} in {games}"


def build_profiles(records, metrics):
    """Percentiles per statistics record on the given metrics, ranked within league and season.

    The records should all come from one position group.
    """
    pools = {}
    for stats in records:
        if (stats.estimated_minutes or 0) >= DEFAULT_MINIMUM_MINUTES:
            pools.setdefault((stats.competition_id, stats.season_id), []).append(stats)

    values = {
        key: {metric: [metric_value(stats, metric) for stats in pool] for metric in metrics}
        for key, pool in pools.items()
    }

    profiles = {}
    for stats in records:
        pool_values = values.get((stats.competition_id, stats.season_id))
        if not pool_values:
            continue
        profiles[stats.id] = {
            metric: calculate_percentile(metric_value(stats, metric), pool_values[metric]) for metric in metrics
        }
    return profiles


def similarity(profile_a, profile_b):
    """0 to 100: 100 means identical percentiles on every shared metric. None if too few metrics are shared."""
    shared = [metric for metric in profile_a if profile_a[metric] is not None and profile_b.get(metric) is not None]
    if len(shared) < max(2, math.ceil(len(profile_a) / 2)):
        return None
    mean_square = sum((profile_a[metric] - profile_b[metric]) ** 2 for metric in shared) / len(shared)
    return round(100 - math.sqrt(mean_square), 1)


def join_words(words):
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"


def explain(target_name, target, match):
    """Why two profiles look alike, and the biggest way they differ, in plain words."""
    shared = [metric for metric in target if target[metric] is not None and match.get(metric) is not None]

    strengths = sorted(
        (metric for metric in shared if target[metric] >= SHARED_STRENGTH and match[metric] >= SHARED_STRENGTH),
        key=lambda metric: -min(target[metric], match[metric]),
    )
    if strengths:
        labels = [METRIC_LABELS.get(metric, metric).lower() for metric in strengths[:3]]
        reason = f"Like {target_name}, strong at {join_words(labels)}."
    else:
        closest = sorted(shared, key=lambda metric: abs(target[metric] - match[metric]))[:2]
        labels = [METRIC_LABELS.get(metric, metric).lower() for metric in closest]
        reason = f"A similar level to {target_name} at {join_words(labels)}." if labels else ""

    difference = None
    if shared:
        metric = max(shared, key=lambda item: abs(target[item] - match[item]))
        gap = match[metric] - target[metric]
        if abs(gap) >= CLEAR_DIFFERENCE:
            label = METRIC_LABELS.get(metric, metric).lower()
            word = "Better" if gap > 0 else "Weaker"
            difference = f"{word} at {label} ({band(match[metric]).lower()}, where {target_name} is {band(target[metric]).lower()})."
    return reason, difference


def player_rows(session):
    return (
        session.query(PlayerStatistics, Player, Team, Competition, Season)
        .join(Player, PlayerStatistics.player_id == Player.id)
        .join(Team, PlayerStatistics.team_id == Team.id)
        .join(Competition, PlayerStatistics.competition_id == Competition.id)
        .join(Season, PlayerStatistics.season_id == Season.id)
    )


def find_similar_players(
    player_name,
    limit=10,
    competition=None,
    exclude_competition=None,
    include_same_team=False,
    same_style=False,
    minimum_minutes=SIMILAR_MINIMUM_MINUTES,
    session_factory=SessionLocal,
):
    """Players whose style is closest to player_name. None if the player is not found.

    same_style keeps only players the style model put in the same playing style.
    """
    if limit < 1:
        raise ValueError("Limit must be at least 1.")

    with session_factory() as session:
        target_row = (
            player_rows(session)
            .filter(Player.name.ilike(player_name))
            .order_by(PlayerStatistics.estimated_minutes.desc().nullslast(), PlayerStatistics.id.asc())
            .first()
        )
        if not target_row:
            return None

        target_stats, target_player, target_team, target_competition, target_season = target_row
        position = target_stats.position or target_player.position
        group = GROUPS.get(group_for(position))
        if group is None:
            raise ValueError(f"Similar players are not available for {position or 'this position'} yet.")

        metrics = group["stats"]
        rows = player_rows(session).filter(PlayerStatistics.position.in_(group["positions"])).all()
        profiles = build_profiles([row[0] for row in rows], metrics)

        target_profile = profiles.get(target_stats.id)
        if target_profile is None:
            raise ValueError(f"{target_player.name} has not played enough to build a profile yet.")

        styles = {
            row.statistics_id: row
            for row in session.query(PlayerStyle).filter(PlayerStyle.group == group_for(position))
        }
        target_style = styles.get(target_stats.id)
        if same_style and target_style is None:
            raise ValueError(f"{target_player.name} has no playing style yet.")

        matches = []
        for stats, player, team, competition_row, season_row in rows:
            if player.id == target_player.id:
                continue
            if (stats.estimated_minutes or 0) < minimum_minutes:
                continue
            if not include_same_team and team.id == target_team.id and season_row.id == target_season.id:
                continue
            if competition and competition_row.name.lower() != competition.lower():
                continue
            if exclude_competition and competition_row.name.lower() == exclude_competition.lower():
                continue
            style = styles.get(stats.id)
            if same_style and (style is None or style.style != target_style.style):
                continue

            profile = profiles.get(stats.id)
            score = similarity(target_profile, profile) if profile else None
            if score is None:
                continue

            reason, difference = explain(target_player.name, target_profile, profile)
            matches.append({
                "name": player.name,
                "nationality": player.nationality,
                "position": stats.position,
                "team": team.name,
                "competition": competition_row.name,
                "season": season_row.name,
                "minutes": stats.estimated_minutes,
                "matches": stats.matches,
                "goals": stats.goals,
                "assists": stats.assists,
                "record": season_record(stats),
                "style": describe_style(style),
                "similarity": score,
                "reason": reason,
                "difference": difference,
            })

        # A player with several records (e.g. a mid-season transfer) appears once, on their closest record
        best = {}
        for match in matches:
            if match["name"] not in best or match["similarity"] > best[match["name"]]["similarity"]:
                best[match["name"]] = match
        ranked = sorted(best.values(), key=lambda item: (-item["similarity"], item["name"]))

        return {
            "player": {
                "name": target_player.name,
                "position": position,
                "team": target_team.name,
                "competition": target_competition.name,
                "season": target_season.name,
                "style": describe_style(target_style),
            },
            "compared_on": [METRIC_LABELS.get(metric, metric) for metric in metrics],
            "minimum_minutes": minimum_minutes,
            "matches": ranked[:limit],
        }
