"""Playing styles: group players by how they play, not just by position.

This is our own machine-learning model (scikit-learn k-means clustering), trained on
the player data inside the backend, so no data leaves our servers.

How it works:
1. Players are split into position groups (attackers, midfielders, full-backs,
   centre-backs, goalkeepers). Only players with at least STYLE_MINIMUM_MINUTES count.
2. Each player gets a percentile on the group's style stats, ranked against the same
   position group in the same league and season. That keeps leagues comparable: a
   striker who wins most headers in Serie A looks like one who does in Ligue 1.
3. Each style starts from a hand-written prototype ("a target man wins headers and
   gets into the box, but rarely dribbles"). K-means starts from those prototypes
   and moves each one to the middle of the players who really play that way. A cluster
   can drift while it moves, so afterwards each one is named after the prototype it
   ended up closest to. Nothing is random, so the same data gives the same result.
4. The result is saved in player_styles: the style, how closely the player matches it
   (0 to 100), and the three stats that set the style apart.

Run it by hand with `python -m app.styles`. app/prepare_database.py also runs it on
every deploy, so styles follow the data.
"""

import numpy as np

from app.database import SessionLocal
from app.models import PlayerStatistics, PlayerStyle
from app.plain_language import METRIC_LABELS
from app.queries import calculate_percentile
from app.report import metric_value

STYLE_MINIMUM_MINUTES = 900
MODEL_VERSION = "kmeans-1"
DEFINING_STATS = 3

# Each group: the positions in it, the stats that describe style, and the styles with
# their prototype percentiles (stats not named start at 50, the middle).
GROUPS = {
    "attackers": {
        "positions": {"Striker", "Winger", "Attacking Midfielder"},
        "stats": [
            "goals_per_90", "shots_per_90", "box_touches_per_90", "aerial_duels_success_rate", "dribbles_per_90",
            "chances_created_per_90", "assists_per_90", "crosses_complete_per_90", "ball_won_opponent_per_90",
            "progressive_passes_complete_per_90",
        ],
        "styles": {
            "target_man": ("Target man", "Wins headers and holds the ball up in the box.",
                           {"aerial_duels_success_rate": 85, "box_touches_per_90": 75, "goals_per_90": 65, "dribbles_per_90": 25}),
            "box_striker": ("Box striker", "Lives in the box and finishes chances.",
                            {"goals_per_90": 85, "shots_per_90": 80, "box_touches_per_90": 85, "chances_created_per_90": 35, "dribbles_per_90": 35}),
            "inside_forward": ("Inside forward", "Cuts inside to shoot, dribble and set up goals.",
                               {"shots_per_90": 75, "dribbles_per_90": 75, "assists_per_90": 65, "goals_per_90": 60, "crosses_complete_per_90": 35}),
            "dribbler": ("Dribbler", "Beats defenders one against one.",
                                 {"dribbles_per_90": 85, "chances_created_per_90": 60, "crosses_complete_per_90": 55}),
            "crossing_winger": ("Crossing winger", "Gets wide and delivers crosses.",
                                {"crosses_complete_per_90": 85, "assists_per_90": 65, "chances_created_per_90": 65, "box_touches_per_90": 35}),
            "creative_playmaker": ("Creative playmaker", "Moves the ball forward and creates chances for others.",
                                   {"chances_created_per_90": 85, "assists_per_90": 75, "progressive_passes_complete_per_90": 80, "box_touches_per_90": 40, "goals_per_90": 40}),
        },
    },
    "midfielders": {
        "positions": {"Midfielder"},
        "stats": [
            "tackles_won_per_90", "interceptions_per_90", "ball_won_opponent_per_90", "pass_accuracy",
            "passes_complete_per_90", "progressive_passes_complete_per_90", "chances_created_per_90",
            "assists_per_90", "dribbles_per_90", "box_touches_per_90",
        ],
        "styles": {
            "ball_winner": ("Ball winner", "Breaks up play with tackles and interceptions.",
                            {"tackles_won_per_90": 85, "interceptions_per_90": 80, "ball_won_opponent_per_90": 65, "chances_created_per_90": 30}),
            "deep_playmaker": ("Deep playmaker", "Sets the tempo from deep with lots of accurate passes.",
                               {"passes_complete_per_90": 85, "pass_accuracy": 80, "progressive_passes_complete_per_90": 80, "box_touches_per_90": 30}),
            "forward_runner": ("Forward-running midfielder", "Gets into the box and runs past players with the ball.",
                               {"box_touches_per_90": 80, "dribbles_per_90": 75, "assists_per_90": 60, "tackles_won_per_90": 40}),
            "creative_midfielder": ("Creative midfielder", "Makes chances and assists from midfield.",
                                    {"chances_created_per_90": 85, "assists_per_90": 80, "dribbles_per_90": 70, "tackles_won_per_90": 30}),
        },
    },
    "full_backs": {
        "positions": {"Fullback"},
        "stats": [
            "tackles_won_per_90", "interceptions_per_90", "aerial_duels_success_rate", "crosses_complete_per_90",
            "chances_created_per_90", "dribbles_per_90", "pass_accuracy", "progressive_passes_complete_per_90",
            "passes_complete_per_90",
        ],
        "styles": {
            "defensive_full_back": ("Defensive full-back", "Defends first: tackles, interceptions and headers.",
                                    {"tackles_won_per_90": 80, "interceptions_per_90": 80, "aerial_duels_success_rate": 65, "crosses_complete_per_90": 30, "chances_created_per_90": 30}),
            "attacking_full_back": ("Attacking full-back", "Gets forward to cross and create.",
                                    {"crosses_complete_per_90": 85, "chances_created_per_90": 80, "dribbles_per_90": 70, "tackles_won_per_90": 40}),
            "ball_playing_full_back": ("Ball-playing full-back", "Keeps the ball and moves it forward with passes.",
                                       {"passes_complete_per_90": 85, "pass_accuracy": 80, "progressive_passes_complete_per_90": 80, "crosses_complete_per_90": 45}),
        },
    },
    "centre_backs": {
        "positions": {"Centre Back"},
        "stats": [
            "aerial_duels_success_rate", "clearances_per_90", "blocks_per_90", "interceptions_per_90",
            "tackles_won_per_90", "tackle_success_rate", "pass_accuracy", "passes_complete_per_90",
            "progressive_passes_complete_per_90",
        ],
        "styles": {
            "stopper": ("Stopper", "Heads and clears everything in and around the box.",
                        {"aerial_duels_success_rate": 80, "clearances_per_90": 85, "blocks_per_90": 75, "pass_accuracy": 35, "progressive_passes_complete_per_90": 35}),
            "ball_playing_defender": ("Ball-playing defender", "Starts attacks from the back with accurate passing.",
                                      {"pass_accuracy": 85, "passes_complete_per_90": 85, "progressive_passes_complete_per_90": 85, "clearances_per_90": 35}),
            "aggressive_defender": ("Aggressive defender", "Steps in to tackle and intercept before the danger.",
                                    {"tackles_won_per_90": 80, "interceptions_per_90": 80, "tackle_success_rate": 65, "clearances_per_90": 45}),
        },
    },
    "goalkeepers": {
        "positions": {"Goalkeeper"},
        "stats": [
            "goals_prevented_per_90", "save_percentage", "high_balls_per_90", "sweeper_actions_per_90",
            "pass_accuracy", "passes_complete_per_90",
        ],
        "styles": {
            "shot_stopper": ("Shot stopper", "Keeps out more shots than expected.",
                             {"goals_prevented_per_90": 80, "save_percentage": 80, "sweeper_actions_per_90": 35, "passes_complete_per_90": 40}),
            "sweeper_keeper": ("Sweeper keeper", "Comes off the line and plays with the feet.",
                               {"sweeper_actions_per_90": 85, "passes_complete_per_90": 80, "pass_accuracy": 75}),
            "commanding_keeper": ("Commanding keeper", "Claims and punches crosses.",
                                  {"high_balls_per_90": 85, "sweeper_actions_per_90": 50}),
        },
    },
}

STYLES = {key: (label, about) for group in GROUPS.values() for key, (label, about, _) in group["styles"].items()}


def group_for(position):
    return next((name for name, group in GROUPS.items() if position in group["positions"]), None)


def style_info(key):
    """A style's name and one-line description, or None."""
    if key not in STYLES:
        return None
    label, about = STYLES[key]
    return {"key": key, "label": label, "about": about}


def prototypes(group):
    return np.array([[weights.get(stat, 50) for stat in group["stats"]] for _, _, weights in group["styles"].values()], dtype=float)


def percentile_matrix(records, stats):
    """Each record's percentile on each stat within its league and season; missing values become 50."""
    pools = {}
    for record in records:
        pools.setdefault((record.competition_id, record.season_id), []).append(record)
    rows = []
    for record in records:
        pool = pools[(record.competition_id, record.season_id)]
        row = []
        for stat in stats:
            value = metric_value(record, stat)
            percentile = calculate_percentile(value, [metric_value(peer, stat) for peer in pool]) if value is not None else None
            row.append(50.0 if percentile is None else float(percentile))
        rows.append(row)
    return np.array(rows, dtype=float)


def fit_group(group, matrix):
    """The style centres, in the same order as the group's styles.

    K-means starts from the prototypes. A cluster can drift towards a different style
    while it settles, so each final cluster is then named after the prototype it ended
    up closest to (one name per cluster, the best overall pairing). With few players
    the prototypes are used as they are.
    """
    centres = prototypes(group)
    if len(matrix) < len(centres) * 5:
        return centres

    # Imported only for training: the web app reads saved styles, so it never loads these large libraries
    from scipy.optimize import linear_sum_assignment
    from sklearn.cluster import KMeans

    model = KMeans(n_clusters=len(centres), init=centres, n_init=1, max_iter=300, random_state=0)
    model.fit(matrix)
    cost = np.linalg.norm(centres[:, None, :] - model.cluster_centers_[None, :, :], axis=2)
    styles, clusters = linear_sum_assignment(cost)
    ordered = np.empty_like(centres)
    ordered[styles] = model.cluster_centers_[clusters]
    return ordered


def match_score(distances):
    """0 to 100: how much closer the player is to their style than to the next one.

    0 is halfway between two styles; 100 is at most half as far from this style as from the next.
    """
    nearest, second = np.sort(distances)[:2]
    if second == 0:
        return 0
    return min(100, round(200 * (1 - nearest / second)))


def defining_stats(group, centres, index):
    """The stats that set this style apart: where it sits furthest above the group's other styles.

    Stats the style's description is about come first, so the labels match the name.
    """
    others = np.delete(centres, index, axis=0).mean(axis=0)
    lead = centres[index] - others
    weights = list(group["styles"].values())[index][2]
    described = [position for position, stat in enumerate(group["stats"]) if weights.get(stat, 50) > 50]
    ranked = sorted(described, key=lambda position: -lead[position])
    ranked += [position for position in np.argsort(-lead) if position not in ranked]
    return [group["stats"][position] for position in ranked[:DEFINING_STATS]]


def assign_styles(records):
    """Style rows for the given statistics records: {statistics_id: {...}}."""
    results = {}
    by_group = {}
    for record in records:
        name = group_for(record.position)
        if name and (record.estimated_minutes or 0) >= STYLE_MINIMUM_MINUTES:
            by_group.setdefault(name, []).append(record)

    for name, members in by_group.items():
        group = GROUPS[name]
        keys = list(group["styles"])
        matrix = percentile_matrix(members, group["stats"])
        centres = fit_group(group, matrix)
        for record, row in zip(members, matrix):
            distances = np.linalg.norm(centres - row, axis=1)
            index = int(np.argmin(distances))
            results[record.id] = {
                "style": keys[index],
                "group": name,
                "match": match_score(distances),
                "defining": ",".join(defining_stats(group, centres, index)),
            }
    return results


def train_styles(session_factory=SessionLocal):
    """Recompute every player's style and replace the player_styles table. Returns the number of players styled."""
    with session_factory() as session:
        records = session.query(PlayerStatistics).order_by(PlayerStatistics.id).all()
        results = assign_styles(records)
        session.query(PlayerStyle).delete()
        session.add_all(
            PlayerStyle(statistics_id=statistics_id, model_version=MODEL_VERSION, **values)
            for statistics_id, values in results.items()
        )
        session.commit()
    return len(results)


def match_words(match):
    """How typical the player is of the style, in words."""
    if match >= 50:
        return "A clear example of this style"
    if match >= 20:
        return "Mostly plays this way"
    return "A mix of styles, closest to this one"


def style_stats(key):
    """The stats a style is known for: the ones its prototype puts above the middle."""
    prototype = next((group["styles"][key][2] for group in GROUPS.values() if key in group["styles"]), {})
    return [stat for stat, level in prototype.items() if level > 50]


def list_styles():
    """Every style with its positions, for the page's style filter."""
    return [
        {**style_info(key), "group": name, "positions": sorted(group["positions"])}
        for name, group in GROUPS.items()
        for key in group["styles"]
    ]


def describe_style(row):
    """A saved style as the API shows it, or None."""
    if row is None:
        return None
    info = style_info(row.style)
    if info is None:
        return None
    stats = [stat for stat in (row.defining or "").split(",") if stat]
    return {**info, "match": row.match, "match_words": match_words(row.match), "defined_by": [METRIC_LABELS.get(stat, stat) for stat in stats]}


if __name__ == "__main__":
    print(f"Styled {train_styles()} players.")
