from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, DateTime, Float, ForeignKey, Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


class PortfolioSnapshot(Base):
    __tablename__ = "portfolio_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    total_krw = Column(Float, nullable=False)
    total_btc_value = Column(Float, nullable=False)
    total_asset_value = Column(Float, nullable=False)

    # Breakdown by coin (JSON text)
    holdings = Column(Text, nullable=False, default="{}")

    # Daily P&L
    daily_profit_loss = Column(Float, default=0)
    daily_profit_loss_pct = Column(Float, default=0)

    # Cumulative
    cumulative_profit_loss = Column(Float, default=0)
    cumulative_profit_loss_pct = Column(Float, default=0)

    snapshot_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="portfolio_snapshots")
