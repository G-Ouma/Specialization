from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Player(Base):
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Stable ID from the data source, such as "statsbomb:5503". Names are not unique across leagues.
    external_id: Mapped[str | None] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    nationality: Mapped[str | None] = mapped_column(String(100))
    # Main position: where the player spent the most minutes across all records
    position: Mapped[str | None] = mapped_column(String(50), nullable=True)

    statistics: Mapped[list["PlayerStatistics"]] = relationship(back_populates="player")
