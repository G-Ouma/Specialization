from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Competition(Base):
    __tablename__ = "competitions"

    # Two countries can each have a "Premier League"
    __table_args__ = (UniqueConstraint("name", "country", name="unique_competition_per_country"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    country: Mapped[str | None] = mapped_column(String(100))

    statistics: Mapped[list["PlayerStatistics"]] = relationship(back_populates="competition")
