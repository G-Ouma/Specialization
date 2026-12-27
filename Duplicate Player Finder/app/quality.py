"""Measures the spotting on made-up seasons where the right answers are known.

The points in matching.py were chosen on seasons 1 to 20. This measures on seasons 201 to 220, which
were not used for choosing them. Run it with: python -m app.quality
"""

import argparse
from collections import Counter
from dataclasses import dataclass, field

from app.matching import LIKELY, find_suspected_pairs
from app.sample_data import clear, make_dataset, save

CHOOSING_SEASONS = range(1, 21)
MEASURING_SEASONS = range(201, 221)


@dataclass
class Quality:
    duplicates: int = 0
    # Real duplicates found, and warnings about two different people, by level
    caught: Counter = field(default_factory=Counter)
    wrong: Counter = field(default_factory=Counter)
    missed: list[str] = field(default_factory=list)
    mistakes: list[str] = field(default_factory=list)


def measure(session, seasons):
    """Try each season in a savepoint that is thrown away, so the database is left as it was."""
    quality = Quality()
    for season in seasons:
        with session.begin_nested() as savepoint:
            clear(session)
            data = make_dataset(season)
            ids = save(session, data)
            real = {(ids[pair.original], ids[pair.copy]): pair for pair in data.duplicates}
            quality.duplicates += len(real)
            for found in find_suspected_pairs(session):
                level = found.comparison.level
                if real.pop((found.first.id, found.second.id), None):
                    quality.caught[level] += 1
                else:
                    quality.wrong[level] += 1
                    quality.mistakes.append(f"{found.first.name} / {found.second.name}: {'; '.join(found.comparison.reasons)}")
            for pair in real.values():
                names = f"{data.players[pair.original].name} / {data.players[pair.copy].name}"
                quality.missed.append(f"{names}: {', '.join(pair.mistakes)}")
            savepoint.rollback()
        session.expunge_all()
    return quality


def report(quality, seasons):
    caught, warnings = quality.caught.total(), quality.caught.total() + quality.wrong.total()
    print(f"{len(seasons)} made-up seasons with {quality.duplicates} duplicates")
    print(f"Caught: {caught} of {quality.duplicates} ({caught / quality.duplicates:.0%}), {quality.caught[LIKELY]} of them as {LIKELY}")
    print(f"Wrong warnings: {quality.wrong.total()} of {warnings} ({quality.wrong.total() / warnings:.0%}), {quality.wrong[LIKELY]} of them as {LIKELY}")
    for title, examples in (("Missed", quality.missed), ("Wrongly flagged", quality.mistakes)):
        print(f"\n{title}, first {min(5, len(examples))}:")
        for example in examples[:5]:
            print(f"  {example}")


def main():
    from app.database import SessionLocal, upgrade_database

    parser = argparse.ArgumentParser(description="Measure how well duplicates are spotted.")
    parser.add_argument("--choosing", action="store_true", help="use the seasons the points were chosen on")
    seasons = CHOOSING_SEASONS if parser.parse_args().choosing else MEASURING_SEASONS

    upgrade_database()
    with SessionLocal() as session:
        report(measure(session, seasons), seasons)


if __name__ == "__main__":
    main()
