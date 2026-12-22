"""Measure how well similar players works, using players who have two records.

Some players appear twice: at two clubs, or in a league and the Africa Cup of Nations.
Most people keep their style when they move, so if we search with one record, the
other one should rank near the top. This reports how near, for every such pair.

Run it with `python -m app.similarity_check` before and after changing similarity.py.
"""

from itertools import permutations
from statistics import median

from app.database import SessionLocal
from app.models import PlayerStatistics
from app.similarity import SIMILAR_MINIMUM_MINUTES, build_profiles, similarity
from app.styles import GROUPS


def other_record_ranks(minimum_minutes=SIMILAR_MINIMUM_MINUTES, session_factory=SessionLocal):
    """For each pair of records, how far down the list the player's other record comes (0 = top, 100 = bottom)."""
    ranks = []
    with session_factory() as session:
        for group in GROUPS.values():
            records = session.query(PlayerStatistics).filter(PlayerStatistics.position.in_(group["positions"])).all()
            profiles = build_profiles(records, group["stats"])
            candidates = [
                record for record in records
                if (record.estimated_minutes or 0) >= minimum_minutes and record.id in profiles
            ]
            by_player = {}
            for record in candidates:
                by_player.setdefault(record.player_id, []).append(record)

            for player_id, own in by_player.items():
                others = [record for record in candidates if record.player_id != player_id]
                for searched, hidden in permutations(own, 2):
                    score = similarity(profiles[searched.id], profiles[hidden.id])
                    if score is None or not others:
                        continue
                    scores = [similarity(profiles[searched.id], profiles[record.id]) for record in others]
                    ahead = sum(1 for other in scores if other is not None and other > score)
                    ranks.append(100 * ahead / len(others))
    return ranks


if __name__ == "__main__":
    for minutes in (900, 450):
        found = other_record_ranks(minutes)
        if not found:
            print(f"{minutes}+ minutes: no player has two records.")
            continue
        top = sum(1 for rank in found if rank <= 10)
        print(
            f"{minutes}+ minutes: {len(found)} pairs. The other record is typically in the top {median(found):.0f}% "
            f"(50% would be guessing), and in the top 10% for {top} of them."
        )
