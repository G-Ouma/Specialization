from sqlalchemy import Float, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class HiddenGem(Base):
    """A player who does more for a role than their team would predict, found by app/gems.py.

    One row per player-season and role. The table is rebuilt whenever the model runs.
    """
    __tablename__ = "hidden_gems"
    __table_args__ = (UniqueConstraint("statistics_id", "role", name="uq_hidden_gems_statistics_role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    statistics_id: Mapped[int] = mapped_column(ForeignKey("player_statistics.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    reason: Mapped[str] = mapped_column(String(400), nullable=False)
    model_version: Mapped[str] = mapped_column(String(20), nullable=False)
