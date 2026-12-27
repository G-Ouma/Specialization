"""The database tables."""

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, ForeignKeyConstraint, Index, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, validates

from app.text import match_key, search_key

# A "shot" is a shot that did not go in. A shot that did is recorded as a "goal".
EVENT_KINDS = ("goal", "assist", "shot", "yellow_card", "red_card")


class Base(DeclarativeBase):
    pass


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)


class Player(Base):
    __tablename__ = "players"
    __table_args__ = (
        CheckConstraint("merged_into_id <> id", name="ck_players_not_merged_into_self"),
        # Finds similar names without reading the whole table
        Index("ix_players_match_name", "match_name", postgresql_using="gin", postgresql_ops={"match_name": "gin_trgm_ops"}),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    # Simple forms of the name, kept in step with it: one for searching, one for spotting duplicates
    search_name: Mapped[str] = mapped_column(String(100), index=True)
    match_name: Mapped[str] = mapped_column(String(100))
    # Optional details: a missing one says nothing about whether two players are the same
    date_of_birth: Mapped[date | None] = mapped_column(Date, index=True)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), index=True)
    position: Mapped[str | None] = mapped_column(String(50))
    shirt_number: Mapped[int | None]
    # Set when this record was merged into another. The record is hidden, never deleted.
    merged_into_id: Mapped[int | None] = mapped_column(ForeignKey("players.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    @validates("name")
    def update_simple_names(self, key, value):
        self.search_name = search_key(value)
        self.match_name = match_key(value)
        return value


class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (CheckConstraint("home_team_id <> away_team_id", name="ck_matches_two_teams"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    played_on: Mapped[date] = mapped_column(Date, index=True)
    home_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    away_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))


class Appearance(Base):
    """One player in one match."""
    __tablename__ = "appearances"
    __table_args__ = (
        UniqueConstraint("match_id", "player_id", name="uq_appearances_match_player"),
        CheckConstraint("minutes BETWEEN 0 AND 130", name="ck_appearances_minutes"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id"))
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    minutes: Mapped[int]
    # The time of saving, not the start of the transaction, so a row that waited for a merge counts as after it
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())


class Event(Base):
    """Something a player did in a match. Totals are counted from these rows and never stored."""
    __tablename__ = "events"
    __table_args__ = (
        # Only a player who appeared in the match can have an event in it. The rule is checked when the
        # transaction is saved, so a merge can move an appearance and its events one after the other.
        ForeignKeyConstraint(
            ["match_id", "player_id"], ["appearances.match_id", "appearances.player_id"],
            name="fk_events_appearance", deferrable=True, initially="DEFERRED",
        ),
        CheckConstraint(f"kind IN ({', '.join(repr(kind) for kind in EVENT_KINDS)})", name="ck_events_kind"),
        CheckConstraint("minute BETWEEN 0 AND 130", name="ck_events_minute"),
        Index("ix_events_player_match", "player_id", "match_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    match_id: Mapped[int]
    player_id: Mapped[int]
    kind: Mapped[str] = mapped_column(String(20))
    minute: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())


class NotDuplicate(Base):
    """Two players a person has said are different people. The lower ID goes first, so a pair is stored once."""
    __tablename__ = "not_duplicates"
    __table_args__ = (
        UniqueConstraint("first_player_id", "second_player_id", name="uq_not_duplicates_pair"),
        CheckConstraint("first_player_id < second_player_id", name="ck_not_duplicates_order"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    first_player_id: Mapped[int] = mapped_column(ForeignKey("players.id"))
    second_player_id: Mapped[int] = mapped_column(ForeignKey("players.id"))
    reason: Mapped[str] = mapped_column(Text)
    decided_by: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Merge(Base):
    """The log of merges. An undo fills in the undone columns; the row is never deleted."""
    __tablename__ = "merges"
    __table_args__ = (
        CheckConstraint("kept_player_id <> merged_player_id", name="ck_merges_two_players"),
        # A record can only be in one active merge at a time, even if two people press Merge together
        Index("uq_merges_active", "merged_player_id", unique=True, postgresql_where=text("undone_at IS NULL")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kept_player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    merged_player_id: Mapped[int] = mapped_column(ForeignKey("players.id"))
    merged_by: Mapped[str] = mapped_column(String(100))
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    undone_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    undone_by: Mapped[str | None] = mapped_column(String(100))
    undo_reason: Mapped[str | None] = mapped_column(Text)


class MergeChange(Base):
    """One row that a merge changed, with its values before and after. Undo reads these."""
    __tablename__ = "merge_changes"
    __table_args__ = (UniqueConstraint("merge_id", "table_name", "row_id", name="uq_merge_changes_row"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    merge_id: Mapped[int] = mapped_column(ForeignKey("merges.id"))
    table_name: Mapped[str] = mapped_column(String(50))
    row_id: Mapped[int]
    before: Mapped[dict] = mapped_column(JSONB)
    # Empty when the merge removed the row, as when two halves of one match become one appearance
    after: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
