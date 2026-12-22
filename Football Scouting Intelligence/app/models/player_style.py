from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class PlayerStyle(Base):
    """A player-season's playing style, worked out by the clustering model in app/styles.py.

    The table is rebuilt whenever the model runs, so it always matches the current data.
    """
    __tablename__ = "player_styles"

    id: Mapped[int] = mapped_column(primary_key=True)
    statistics_id: Mapped[int] = mapped_column(ForeignKey("player_statistics.id", ondelete="CASCADE"), nullable=False, unique=True)
    group: Mapped[str] = mapped_column(String(30), nullable=False)
    style: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    match: Mapped[int] = mapped_column(Integer, nullable=False)
    defining: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    model_version: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
