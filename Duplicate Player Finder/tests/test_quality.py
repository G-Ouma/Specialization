from sqlalchemy import func, select

from app.matching import LIKELY
from app.models import Player
from app.quality import MEASURING_SEASONS, measure


def test_spotting_stays_good_enough(session):
    session.add(Player(name="Already Here"))
    session.flush()
    quality = measure(session, MEASURING_SEASONS[:5])

    assert quality.caught.total() + len(quality.missed) == quality.duplicates == 80
    assert quality.caught.total() >= 0.9 * quality.duplicates
    assert quality.wrong.total() <= 0.1 * quality.caught.total()
    assert quality.wrong[LIKELY] == 0
    # What was in the database before is still there
    assert session.scalar(select(func.count()).select_from(Player)) == 1
