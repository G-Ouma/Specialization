"""What the API accepts and returns."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.text import search_key

Position = Literal["Goalkeeper", "Defender", "Midfielder", "Forward"]
# There are no logins yet, so the page offers these made-up users
User = Literal["Amina", "Peter", "Grace"]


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
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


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
