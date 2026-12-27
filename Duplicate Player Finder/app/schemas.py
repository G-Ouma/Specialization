"""What the API accepts and returns."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.models import EVENT_KINDS
from app.text import search_key

Position = Literal["Goalkeeper", "Defender", "Midfielder", "Forward"]
# There are no logins yet, so the page offers these made-up users
User = Literal["Amina", "Peter", "Grace"]
# Everyone can add players, but only reviewers can merge them or mark them as different people
REVIEWERS = ("Grace",)

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class PlayerDetails(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
    date_of_birth: date | None = None
    team_id: int | None = None
    position: Position | None = None
    shirt_number: Annotated[int, Field(ge=1, le=99)] | None = None

    @field_validator("name")
    @classmethod
    def name_has_letters(cls, value):
        if not any(char.isalpha() for char in search_key(value)):
            raise ValueError("The name needs at least one letter")
        return " ".join(value.split())

    @field_validator("date_of_birth")
    @classmethod
    def born_in_the_past(cls, value):
        if value and not date(1950, 1, 1) <= value <= date.today():
            raise ValueError("The date of birth must be between 1950 and today")
        return value


class DifferentPerson(BaseModel):
    """A lookalike the user has checked and says is somebody else."""
    player_id: int
    reason: Reason


class NewPlayer(PlayerDetails):
    user: User
    different_from: list[DifferentPerson] = []


class TotalsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    matches: int
    minutes: int
    goals: int
    assists: int
    shots: int
    yellow_cards: int
    red_cards: int


class PlayerOut(BaseModel):
    id: int
    name: str
    date_of_birth: date | None
    team: str | None
    position: str | None
    shirt_number: int | None
    totals: TotalsOut


class LookalikeOut(BaseModel):
    player: PlayerOut
    level: str
    reasons: list[str]


class CheckOut(BaseModel):
    lookalikes: list[LookalikeOut]


class DuplicateWarning(CheckOut):
    detail: str


class TeamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class OptionsOut(BaseModel):
    """The choices in the page's lists."""
    teams: list[TeamOut]
    positions: list[str]
    users: list[str]
    reviewers: list[str]


class SuspectedPairOut(BaseModel):
    first: PlayerOut
    second: PlayerOut
    level: str
    reasons: list[str]


class DuplicatesOut(BaseModel):
    pairs: list[SuspectedPairOut]


class NotTheSame(BaseModel):
    first_id: int
    second_id: int
    user: User
    reason: Reason


Detail = Literal["name", "date_of_birth", "team_id", "position", "shirt_number"]


class MergePair(BaseModel):
    keep_id: int
    merge_id: int


class MergeRequest(MergePair):
    user: User
    # Details to copy from the record that will be hidden
    take_from_merged: list[Detail] = []
    # The real minutes for each match in which both records appear, by match ID
    minutes: dict[int, int] = {}
    reason: Reason | None = None


class SharedMatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    match_id: int
    played_on: date
    home: str
    away: str
    kept_minutes: int
    merged_minutes: int
    length: int
    suggested_minutes: int


class PreviewOut(BaseModel):
    kept: PlayerOut
    merged: PlayerOut
    level: str | None
    reasons: list[str]
    warnings: list[str]
    suggested_details: list[Detail]
    shared: list[SharedMatchOut]


class MergeOut(BaseModel):
    merge_id: int
    player: PlayerOut


class MergeRecord(BaseModel):
    """One line of the history."""
    id: int
    kept_id: int
    kept_name: str
    merged_id: int
    merged_name: str
    merged_by: str
    created_at: datetime
    reason: str | None
    undone_at: datetime | None
    undone_by: str | None
    undo_reason: str | None


class HistoryOut(BaseModel):
    merges: list[MergeRecord]


class AddedSinceOut(BaseModel):
    """Something entered after the merge, and the player it belongs to after the undo."""
    model_config = ConfigDict(from_attributes=True)

    match_id: int
    played_on: date
    home: str
    away: str
    new_match: bool
    events: int
    player_id: int


class UndoOut(BaseModel):
    kept: PlayerOut
    restored: PlayerOut
    added_since: list[AddedSinceOut]
    changed_since: list[str]


class UndoRequest(BaseModel):
    user: User
    reason: Reason


class NewEvent(BaseModel):
    player_id: int
    kind: Literal[EVENT_KINDS]
    minute: Annotated[int, Field(ge=0, le=130)]


class EventOut(NewEvent):
    id: int
    match_id: int
