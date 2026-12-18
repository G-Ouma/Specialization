"""Turn scouting numbers into words a team manager can read without a stats background.

Percentiles become bands ("Top 7%", "Average") and dots out of 10, and each
candidate gets a one-line headline plus a few concrete facts.
"""

METRIC_LABELS = {
    "goals_per_90": "Scoring goals",
    "shots_per_90": "Shooting",
    "box_touches_per_90": "Getting into the box",
    "assists_per_90": "Setting up goals",
    "chances_created_per_90": "Creating chances",
    "dribbles_per_90": "Beating players",
    "progressive_passes_complete_per_90": "Moving the ball forward",
    "tackles_won_per_90": "Winning tackles",
    "interceptions_per_90": "Reading the game",
    "ball_won_opponent_per_90": "Winning the ball high",
    "pass_accuracy": "Keeping the ball",
    "aerial_duels_success_rate": "Winning headers",
    "clearances_per_90": "Clearing danger",
    "tackle_success_rate": "Tackling cleanly",
}

POSITION_PLURALS = {
    "Striker": "strikers",
    "Winger": "wingers",
    "Attacking Midfielder": "attacking midfielders",
    "Midfielder": "midfielders",
    "Centre Back": "centre-backs",
    "Full Back": "full-backs",
    "Goalkeeper": "goalkeepers",
}


def band(percentile):
    """A percentile as words: Top N% for the best quarter, then average bands."""
    if percentile is None:
        return "Not enough data"
    if percentile >= 75:
        return f"Top {max(1, round(100 - percentile))}%"
    if percentile >= 55:
        return "Above average"
    if percentile >= 45:
        return "Average"
    if percentile >= 25:
        return "Below average"
    return "Well below average"


def dots(percentile):
    """A percentile as dots out of 10, each dot beating 1 in 10 players."""
    if percentile is None:
        return 0
    return max(0, min(10, round(percentile / 10)))


def rating(metric, percentile):
    return {
        "metric": metric,
        "label": METRIC_LABELS.get(metric, metric.replace("_", " ").capitalize()),
        "percentile": percentile,
        "band": band(percentile),
        "dots": dots(percentile),
    }


def peers_for(positions):
    """What to call the players a candidate was ranked against."""
    if len(positions) == 1:
        return POSITION_PLURALS.get(positions[0], "players")
    if "Midfielder" in positions:
        return "attackers and midfielders"
    return "attacking players"


def headline(peers, competition, ratings):
    """One sentence on the player's strongest area, against the players they were ranked with."""
    rated = [item for item in ratings if item["percentile"] is not None]
    if not rated:
        return "Not enough data to rank this player yet."

    best = max(rated, key=lambda item: item["percentile"])
    in_ten = round(best["percentile"] / 10)

    if in_ten >= 9:
        return f"{best['label']}: better than 9 in 10 {peers} in {competition}."
    if in_ten >= 6:
        return f"{best['label']}: better than {in_ten} in 10 {peers} in {competition}."
    return f"No standout strength yet. Best area: {best['label'].lower()} ({best['band'].lower()})."


def count(number, word):
    return f"{number} {word}" if number == 1 else f"{number} {word}s"


def facts(statistics):
    """Concrete, countable facts from the season, in plain words."""
    items = []
    games = statistics.matches
    goals = statistics.goals or 0
    assists = statistics.assists or 0
    minutes = statistics.estimated_minutes or 0

    if games:
        items.append(f"{count(goals, 'goal')} and {count(assists, 'assist')} in {count(games, 'game')}")
    if goals and minutes:
        items.append(f"Scores every {round(minutes / goals)} minutes")
    if statistics.shots and minutes >= 90:
        shots_per_game = statistics.shots / minutes * 90
        conversion = round(goals / statistics.shots * 100)
        items.append(f"Takes {shots_per_game:.1f} shots a game and scores {conversion}% of them")
    return items


def describe(statistics, competition, percentiles, peers):
    ratings = [rating(metric, value) for metric, value in percentiles.items()]
    return {
        "headline": headline(peers, competition, ratings),
        "facts": facts(statistics),
        "ratings": ratings,
    }
