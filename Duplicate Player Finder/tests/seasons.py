"""A small season for the merge and undo tests."""

from datetime import date

from sqlalchemy import select

from app.models import Appearance, Event, Match, Merge, MergeChange, Player, Team
from app.players import totals_for
from app.schemas import REVIEWERS

REVIEWER = REVIEWERS[0]


class Season:
    """Two clubs, and two records of Brian Otieno who played one match each."""

    def __init__(self, session):
        self.session = session
        self.home, self.away = Team(name="Home FC"), Team(name="Away FC")
        session.add_all([self.home, self.away])
        session.flush()
        self.kept = self.player("Brian Otieno", date_of_birth=date(2001, 4, 10), team_id=self.home.id)
        self.merged = self.player("Bryan Otieno", position="Forward", team_id=self.home.id)
        self.first, self.second = self.match(1), self.match(8)
        self.play(self.first, self.kept, 90, "goal", "shot")
        self.play(self.second, self.merged, 70, "goal", "assist", "yellow_card")

    def player(self, name, **details):
        player = Player(name=name, **details)
        self.session.add(player)
        self.session.flush()
        return player.id

    def match(self, day):
        match = Match(played_on=date(2026, 3, day), home_team_id=self.home.id, away_team_id=self.away.id)
        self.session.add(match)
        self.session.flush()
        return match.id

    def play(self, match, player, minutes, *events, team=None):
        self.session.add(Appearance(match_id=match, player_id=player, team_id=(team or self.home).id, minutes=minutes))
        self.session.flush()
        self.session.add_all(Event(match_id=match, player_id=player, kind=kind, minute=10) for kind in events)
        self.session.flush()

    def totals(self, player):
        return totals_for(self.session, [player])[player]


def snapshot(session):
    """Every row of every table that a merge could change."""
    tables = (Player, Appearance, Event, Merge, MergeChange)
    return {table.__tablename__: sorted(tuple(row) for row in session.execute(select(table.__table__))) for table in tables}
