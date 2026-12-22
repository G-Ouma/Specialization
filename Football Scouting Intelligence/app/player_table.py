"""One table of every player for scouts: filter, rank, sort, page and export.

Each stat comes with a percentile against players in the same position,
league and season (with at least DEFAULT_MINIMUM_MINUTES), so a filter such as
"top 25% for scoring" means the same thing in every league.
"""

import csv
import io

from sqlalchemy import func

from app.database import SessionLocal
from app.models import Competition, Player, PlayerStatistics, PlayerStyle, Season, Team
from app.plain_language import METRIC_LABELS
from app.queries import DEFAULT_MINIMUM_MINUTES, calculate_percentile, per_90
from app.styles import STYLES, describe_style
from app.text import search_key

# key: (label, group). Groups drive the column presets in the page.
COLUMNS = {
    "matches": ("Games", "basics"),
    "minutes": ("Minutes", "basics"),
    "goals": ("Goals", "basics"),
    "assists": ("Assists", "basics"),
    "goals_per_90": (METRIC_LABELS["goals_per_90"], "attacking"),
    "shots_per_90": (METRIC_LABELS["shots_per_90"], "attacking"),
    "box_touches_per_90": (METRIC_LABELS["box_touches_per_90"], "attacking"),
    "aerial_duels_success_rate": (METRIC_LABELS["aerial_duels_success_rate"], "attacking"),
    "assists_per_90": (METRIC_LABELS["assists_per_90"], "creating"),
    "chances_created_per_90": (METRIC_LABELS["chances_created_per_90"], "creating"),
    "dribbles_per_90": (METRIC_LABELS["dribbles_per_90"], "creating"),
    "crosses_complete_per_90": (METRIC_LABELS["crosses_complete_per_90"], "creating"),
    "pass_accuracy": (METRIC_LABELS["pass_accuracy"], "passing"),
    "passes_complete_per_90": (METRIC_LABELS["passes_complete_per_90"], "passing"),
    "progressive_passes_complete_per_90": (METRIC_LABELS["progressive_passes_complete_per_90"], "passing"),
    "tackles_won_per_90": (METRIC_LABELS["tackles_won_per_90"], "defending"),
    "tackle_success_rate": (METRIC_LABELS["tackle_success_rate"], "defending"),
    "interceptions_per_90": (METRIC_LABELS["interceptions_per_90"], "defending"),
    "ball_won_opponent_per_90": (METRIC_LABELS["ball_won_opponent_per_90"], "defending"),
    "clearances_per_90": (METRIC_LABELS["clearances_per_90"], "defending"),
    "blocks_per_90": (METRIC_LABELS["blocks_per_90"], "defending"),
    "goals_prevented_per_90": (METRIC_LABELS["goals_prevented_per_90"], "goalkeeping"),
    "save_percentage": (METRIC_LABELS["save_percentage"], "goalkeeping"),
    "high_balls_per_90": (METRIC_LABELS["high_balls_per_90"], "goalkeeping"),
    "sweeper_actions_per_90": (METRIC_LABELS["sweeper_actions_per_90"], "goalkeeping"),
    "saves": ("Saves", "goalkeeping"),
    "goals_conceded": ("Goals let in", "goalkeeping"),
    "yellow_cards": ("Yellow cards", "discipline"),
    "red_cards": ("Red cards", "discipline"),
}

# Plain counts: no percentile, since more minutes means more of them
COUNT_COLUMNS = {"matches", "minutes", "goals", "assists", "saves", "goals_conceded", "yellow_cards", "red_cards"}

# Stats held only as season totals
TOTALS_FOR_PER_90 = {
    "chances_created_per_90": "chances_created",
    "clearances_per_90": "clearances",
    "blocks_per_90": "blocks",
}

TEXT_SORTS = {"name", "position", "team", "competition"}
MAX_EXPORT_ROWS = 5000


def column_value(stats, key):
    if key == "minutes":
        return stats.estimated_minutes
    if key in TOTALS_FOR_PER_90:
        return per_90(stats, TOTALS_FOR_PER_90[key])
    value = getattr(stats, key)
    return round(value, 2) if isinstance(value, float) else value


def column_unit(key):
    """What the number means, e.g. 'goals per 90' or '% won'."""
    if key == "ball_won_opponent_per_90":
        return "balls won in their half per 90"
    if key == "goals_prevented_per_90":
        return "goals kept out per 90, vs an average keeper"
    if key == "high_balls_per_90":
        return "catches and punches per 90"
    if key.endswith("_per_90"):
        return key[:-len("_per_90")].replace("_complete", "").replace("_", " ") + " per 90"
    return {
        "pass_accuracy": "% of passes",
        "aerial_duels_success_rate": "% of headers won",
        "tackle_success_rate": "% of tackles won",
        "save_percentage": "% of shots on target saved",
    }.get(key, "")


def list_columns():
    return [
        {"key": key, "label": label, "unit": column_unit(key), "group": group, "ranked": key not in COUNT_COLUMNS}
        for key, (label, group) in COLUMNS.items()
    ]


def parse_conditions(at_least):
    """'goals_per_90:75' -> {'goals_per_90': 75.0}. Raises ValueError for unknown stats or levels."""
    conditions = {}
    for item in at_least or []:
        key, _, level = item.partition(":")
        if key not in COLUMNS or key in COUNT_COLUMNS:
            raise ValueError(f"Can't filter on {key!r}. Use one of: {', '.join(k for k in COLUMNS if k not in COUNT_COLUMNS)}.")
        try:
            level = float(level)
        except ValueError:
            raise ValueError(f"The level for {key} must be a number from 0 to 100.") from None
        if not 0 <= level <= 100:
            raise ValueError(f"The level for {key} must be a number from 0 to 100.")
        conditions[key] = level
    return conditions


def build_rows(session):
    records = (
        session.query(PlayerStatistics, Player, Team, Competition, Season)
        .join(Player, PlayerStatistics.player_id == Player.id)
        .join(Team, PlayerStatistics.team_id == Team.id)
        .join(Competition, PlayerStatistics.competition_id == Competition.id)
        .join(Season, PlayerStatistics.season_id == Season.id)
        .all()
    )

    styles = {row.statistics_id: row for row in session.query(PlayerStyle)}

    ranked = [key for key in COLUMNS if key not in COUNT_COLUMNS]
    pools = {}
    for stats, *_ in records:
        if (stats.estimated_minutes or 0) >= DEFAULT_MINIMUM_MINUTES:
            pools.setdefault((stats.position, stats.competition_id, stats.season_id), []).append(stats)
    pool_values = {
        key: {column: [column_value(stats, column) for stats in pool] for column in ranked}
        for key, pool in pools.items()
    }

    rows = []
    for stats, player, team, competition, season in records:
        values = pool_values.get((stats.position, stats.competition_id, stats.season_id))
        rows.append({
            "name": player.name,
            "search_name": player.search_name or "",
            "nationality": player.nationality,
            "position": stats.position or player.position,
            "team": team.name,
            "competition": competition.name,
            "season": season.name,
            "style": describe_style(styles.get(stats.id)),
            "values": {column: column_value(stats, column) for column in COLUMNS},
            "percentiles": {
                column: calculate_percentile(column_value(stats, column), values[column]) if values else None
                for column in ranked
            },
        })
    return rows


# Built rows for the live database, reused until the statistics or styles change.
# Building them ranks every player on every stat, which takes most of a second.
_live_cache = {"signature": None, "rows": None}


def cached_rows(session, session_factory):
    if session_factory is not SessionLocal:
        return build_rows(session)
    signature = session.query(func.count(PlayerStatistics.id), func.max(PlayerStatistics.id), func.sum(PlayerStatistics.estimated_minutes)).one()
    # Retraining replaces every style row, so the highest id moves
    signature = (*signature, session.query(func.max(PlayerStyle.id)).scalar())
    if _live_cache["signature"] != signature:
        _live_cache.update(signature=signature, rows=build_rows(session))
    return _live_cache["rows"]


def filter_rows(rows, name, position, competition, season, exclude_competition, nationality, minimum_minutes, conditions, style=None):
    key = search_key(name) if name else None

    def keep(row):
        if key and key not in row["search_name"]:
            return False
        if position and row["position"] != position:
            return False
        if competition and row["competition"].lower() != competition.lower():
            return False
        if season and row["season"].lower() != season.lower():
            return False
        if exclude_competition and row["competition"].lower() == exclude_competition.lower():
            return False
        if nationality and (row["nationality"] or "").lower() != nationality.lower():
            return False
        if style and (row["style"] or {}).get("key") != style:
            return False
        if (row["values"]["minutes"] or 0) < minimum_minutes:
            return False
        return all((row["percentiles"][column] or 0) >= 100 - level for column, level in conditions.items())

    return [row for row in rows if keep(row)]


def sort_rows(rows, sort, order):
    descending = order != "asc"
    if sort in TEXT_SORTS:
        return sorted(rows, key=lambda row: (row[sort] or "").lower(), reverse=descending)
    if sort not in COLUMNS:
        raise ValueError(f"Can't sort by {sort!r}.")
    present = [row for row in rows if row["values"][sort] is not None]
    missing = [row for row in rows if row["values"][sort] is None]
    present.sort(key=lambda row: (row["values"][sort], row["name"]), reverse=descending)
    return present + sorted(missing, key=lambda row: row["name"])


def search_table(
    name=None,
    position=None,
    competition=None,
    season=None,
    exclude_competition=None,
    nationality=None,
    minimum_minutes=DEFAULT_MINIMUM_MINUTES,
    at_least=None,
    style=None,
    sort="goals",
    order="desc",
    limit=25,
    offset=0,
    session_factory=SessionLocal,
):
    """at_least items look like 'goals_per_90:25', meaning top 25% for that stat."""
    if limit < 1 or offset < 0:
        raise ValueError("Limit must be at least 1 and offset can't be negative.")
    if style and style not in STYLES:
        raise ValueError(f"Unknown playing style. Choose one of: {', '.join(STYLES)}.")
    conditions = parse_conditions(at_least)

    with session_factory() as session:
        rows = cached_rows(session, session_factory)

    rows = filter_rows(rows, name, position, competition, season, exclude_competition, nationality, minimum_minutes, conditions, style)
    rows = [{key: value for key, value in row.items() if key != "search_name"} for row in sort_rows(rows, sort, order)]

    return {
        "total": len(rows),
        "offset": offset,
        "limit": limit,
        "minimum_minutes": minimum_minutes,
        "columns": list_columns(),
        "rows": rows[offset:offset + limit],
    }


def table_csv(columns=None, **filters):
    """The filtered table as CSV text, with every matching row up to MAX_EXPORT_ROWS."""
    chosen = [key for key in (columns or COLUMNS) if key in COLUMNS]
    result = search_table(limit=MAX_EXPORT_ROWS, offset=0, **filters)

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    header = ["Player", "Position", "Team", "League", "Season", "Nationality", "Playing style"]
    for key in chosen:
        unit = column_unit(key)
        header.append(f"{COLUMNS[key][0]} ({unit})" if unit else COLUMNS[key][0])
        if key not in COUNT_COLUMNS:
            header.append(f"{COLUMNS[key][0]} (percentile)")
    writer.writerow(header)

    for row in result["rows"]:
        line = [row["name"], row["position"], row["team"], row["competition"], row["season"], row["nationality"] or "", (row["style"] or {}).get("label", "")]
        for key in chosen:
            line.append("" if row["values"][key] is None else row["values"][key])
            if key not in COUNT_COLUMNS:
                percentile = row["percentiles"][key]
                line.append("" if percentile is None else round(percentile))
        writer.writerow(line)
    return buffer.getvalue()
