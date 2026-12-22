"""Hidden gems: players who do more than their team would predict.

A striker in a side that hardly attacks gets fewer shots than an equal striker at a big
club, and a midfielder whose team has little of the ball completes fewer passes. The
normal ranking misses these players. This model allows for the team, then ranks again.

How it works, for each role in app/scouting.py:
1. The team around each player is described by three numbers: the passes, shots and goals
   of the player's team-mates per game, compared with the other teams in the league.
2. A ridge regression learns how much those numbers explain each of the role's stats.
   It is always tested on clubs it was not trained on. If it can't explain at least
   CONTEXT_HELPS of the differences there, the stat is left as it is: passing depends a
   lot on the team, tackling hardly at all.
3. A player's stat becomes "actual minus expected for this team", ranked within the
   league, and the role's usual weights turn those ranks into a score out of 100.
4. A hidden gem scores at least GEM_SCORE, does at least as well as in the normal ranking,
   plays for a team outside the league's top scorers, and has few goals and assists.

There is no right answer in one season of data to prove a gem is a good signing. That
needs later seasons.

Run it by hand with `python -m app.gems`. app/prepare_database.py also runs it on deploy.
"""

from collections import Counter

import numpy as np

from app.database import SessionLocal
from app.models import Competition, HiddenGem, PlayerStatistics, Team
from app.plain_language import METRIC_LABELS
from app.queries import calculate_percentile
from app.scouting import ROLES, SCOUTING_MINIMUM_MINUTES, metric_value

MODEL_VERSION = "ridge-1"
CONTEXT_STATS = ("passes_complete", "shots", "goals")
CONTEXT_HELPS = 0.05  # share of the differences explained, on clubs left out of training
RIDGE = 5.0
FOLDS = 5
GEM_SCORE = 75
LEAGUE_MINIMUM = 10  # fewer players than this for the role is too few to rank
TEAM_RANK_LIMIT = 60  # the team outscores less than this % of its league
OUTPUT_RANK_LIMIT = 75  # the player's goals + assists beat less than this % of the role's pool
LOW_SCORING_TEAM = 25


def team_key(statistics):
    return statistics.team_id, statistics.competition_id, statistics.season_id


def league_key(statistics):
    return statistics.competition_id, statistics.season_id


def by_league(records):
    """Positions in the list of each league's records."""
    leagues = {}
    for index, record in enumerate(records):
        leagues.setdefault(league_key(record), []).append(index)
    return [np.array(indexes) for indexes in leagues.values()]


def standardise(values, leagues):
    """Difference from the league average, in league standard deviations. Missing values count as average."""
    result = np.array(values, dtype=float)
    for indexes in leagues:
        known = result[indexes][~np.isnan(result[indexes])]
        mean = known.mean() if len(known) else 0.0
        spread = known.std() if len(known) else 0.0
        result[indexes] = np.nan_to_num((result[indexes] - mean) / (spread or 1.0))
    return result


def percentiles(values, leagues):
    result = np.zeros(len(values))
    for indexes in leagues:
        pool = [float(value) for value in values[indexes]]
        result[indexes] = [calculate_percentile(value, pool) for value in pool]
    return result


def team_totals(records):
    totals = {}
    for record in records:
        total = totals.setdefault(team_key(record), np.zeros(len(CONTEXT_STATS) + 1))
        total += [getattr(record, stat) or 0 for stat in (*CONTEXT_STATS, "estimated_minutes")]
    return totals


def team_context(members, totals, leagues):
    """What the player's team-mates do per game, against other teams in the league. The player is left out."""
    rows = []
    for record in members:
        own = np.array([getattr(record, stat) or 0 for stat in (*CONTEXT_STATS, "estimated_minutes")], dtype=float)
        *amounts, minutes = totals[team_key(record)] - own
        rows.append([amount / minutes * 990 if minutes > 0 else np.nan for amount in amounts])
    matrix = np.array(rows, dtype=float)
    return np.column_stack([standardise(matrix[:, column], leagues) for column in range(matrix.shape[1])])


def expected_values(context, values, members):
    """Each player's expected value given their team, from a model that never saw that team."""
    teams = {key: index for index, key in enumerate(sorted({team_key(record) for record in members}))}
    folds = np.array([teams[team_key(record)] % FOLDS for record in members])
    design = np.column_stack([np.ones(len(members)), context])
    penalty = RIDGE * np.diag([0.0] + [1.0] * context.shape[1])
    expected = np.zeros(len(members))
    for fold in range(FOLDS):
        held_out, train = folds == fold, folds != fold
        if not held_out.any() or not train.any():
            continue
        weights = np.linalg.solve(design[train].T @ design[train] + penalty, design[train].T @ values[train])
        expected[held_out] = design[held_out] @ weights
    return expected


def explained(values, expected):
    """Share of the differences between players that the team explains (1 = all, 0 or below = none)."""
    total = float((values ** 2).sum())
    return 1 - float(((values - expected) ** 2).sum()) / total if total else 0.0


def score_role(role, members, totals):
    """Normal and team-adjusted scores for a role, plus the stats behind them."""
    leagues = by_league(members)
    context = team_context(members, totals, leagues)
    result = {"normal": np.zeros(len(members)), "adjusted": np.zeros(len(members)), "stats": {}}
    for metric, weight in ROLES[role][2].items():
        raw = [metric_value(record, metric) for record in members]
        values = standardise([np.nan if value is None else value for value in raw], leagues)
        expected = expected_values(context, values, members)
        share = explained(values, expected)
        uses_team = share >= CONTEXT_HELPS
        normal = percentiles(values, leagues)
        adjusted = percentiles(values - expected, leagues) if uses_team else normal
        result["normal"] += weight * normal
        result["adjusted"] += weight * adjusted
        result["stats"][metric] = {"normal": normal, "adjusted": adjusted, "uses_team": uses_team, "explained": share}
    return result


def join_labels(metrics):
    labels = [METRIC_LABELS.get(metric, metric).lower() for metric in metrics]
    return " and ".join(labels)


def explain_gem(index, scored, team, league, team_rank):
    """Two plain sentences on why this player is a hidden gem."""
    stats = scored["stats"]
    lifted = sorted(
        (
            metric for metric, stat in stats.items()
            if stat["uses_team"] and stat["adjusted"][index] >= 70 and stat["adjusted"][index] > stat["normal"][index]
        ),
        key=lambda metric: stats[metric]["normal"][index] - stats[metric]["adjusted"][index],
    )[:2]
    league = f"the {league}" if league.endswith(("League", "Nations")) else league
    side = "one of the lowest-scoring teams" if team_rank < LOW_SCORING_TEAM else "outside the top scorers"
    start = f"Played for {team}, {side} in {league}."
    if lifted:
        return f"{start} Did more than you'd expect in that team at {join_labels(lifted)}."
    best = sorted(stats, key=lambda metric: -stats[metric]["adjusted"][index])[:2]
    return f"{start} Still stood out at {join_labels(best)}."


def find_gems(session):
    """Hidden gems for every role: a list of rows for the hidden_gems table."""
    rows = (
        session.query(PlayerStatistics, Team.name, Competition.name)
        .join(Team, PlayerStatistics.team_id == Team.id)
        .join(Competition, PlayerStatistics.competition_id == Competition.id)
        .order_by(PlayerStatistics.id)
        .all()
    )
    totals = team_totals([row[0] for row in rows])
    league_goals = {}
    for (_, competition, season), total in totals.items():
        league_goals.setdefault((competition, season), []).append(total[CONTEXT_STATS.index("goals")])

    gems = []
    for role, (_, positions, _) in ROLES.items():
        pool = [row for row in rows if row[0].position in positions and (row[0].estimated_minutes or 0) >= SCOUTING_MINIMUM_MINUTES]
        sizes = Counter(league_key(row[0]) for row in pool)
        pool = [row for row in pool if sizes[league_key(row[0])] >= LEAGUE_MINIMUM]
        if not pool:
            continue
        members = [row[0] for row in pool]
        leagues = by_league(members)
        scored = score_role(role, members, totals)
        output = np.array([(record.goals or 0) + (record.assists or 0) for record in members])
        output_rank = np.zeros(len(members))
        for indexes in leagues:
            output_rank[indexes] = [100 * np.mean(output[indexes] < value) for value in output[indexes]]

        for index, (record, team, league) in enumerate(pool):
            goals = totals[team_key(record)][CONTEXT_STATS.index("goals")]
            team_rank = 100 * np.mean(np.array(league_goals[league_key(record)]) < goals)
            if (
                scored["adjusted"][index] >= GEM_SCORE
                and scored["adjusted"][index] >= scored["normal"][index]
                and team_rank < TEAM_RANK_LIMIT
                and output_rank[index] < OUTPUT_RANK_LIMIT
            ):
                gems.append({
                    "statistics_id": record.id,
                    "role": role,
                    "score": round(float(scored["adjusted"][index]), 1),
                    "reason": explain_gem(index, scored, team, league, team_rank),
                })
    return gems


def train_gems(session_factory=SessionLocal):
    """Find the hidden gems again and replace the hidden_gems table. Returns how many were found."""
    with session_factory() as session:
        gems = find_gems(session)
        session.query(HiddenGem).delete()
        session.add_all(HiddenGem(model_version=MODEL_VERSION, **gem) for gem in gems)
        session.commit()
    return len(gems)


def print_team_effect(session_factory=SessionLocal):
    """How much the team explains each stat, on clubs left out of training."""
    with session_factory() as session:
        records = session.query(PlayerStatistics).order_by(PlayerStatistics.id).all()
        totals = team_totals(records)
        for role, (label, positions, _) in ROLES.items():
            members = [r for r in records if r.position in positions and (r.estimated_minutes or 0) >= SCOUTING_MINIMUM_MINUTES]
            if not members:
                continue
            print(f"\n{label}")
            for metric, stat in score_role(role, members, totals)["stats"].items():
                used = "allowed for" if stat["uses_team"] else "left as it is"
                print(f"  {METRIC_LABELS.get(metric, metric):28} team explains {max(0, stat['explained']):4.0%}  {used}")


if __name__ == "__main__":
    print(f"Found {train_gems()} hidden gems across {len(ROLES)} roles.")
    print_team_effect()
