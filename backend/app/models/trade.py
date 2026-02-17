from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, DateTime, Float, ForeignKey, Enum,
)
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class TradeSide(str, enum.Enum):
    BUY = "buy"
    SELL = "sell"


class Trade(Base):
    __tablename__ = "trades"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    strategy_id = Column(Integer, ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True)

    market = Column(String(20), nullable=False)
    side = Column(Enum(TradeSide), nullable=False)

    price = Column(Float, nullable=False)
    volume = Column(Float, nullable=False)
    total_krw = Column(Float, nullable=False)
    fee = Column(Float, default=0)

    # Profit tracking (for sell trades)
    profit_loss = Column(Float, nullable=True)
    profit_loss_pct = Column(Float, nullable=True)

    executed_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="trades")
    strategy = relationship("Strategy", back_populates="trades")
