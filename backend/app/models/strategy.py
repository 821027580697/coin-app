from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, Float, ForeignKey, Text, Enum,
)
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class StrategyType(str, enum.Enum):
    GRID = "grid"
    DCA = "dca"
    TREND = "trend"
    SCALPING = "scalping"
    AI = "ai"


class StrategyStatus(str, enum.Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"
    ERROR = "error"


class Strategy(Base):
    __tablename__ = "strategies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    api_key_id = Column(Integer, ForeignKey("api_keys.id", ondelete="SET NULL"), nullable=True)

    name = Column(String(200), nullable=False)
    strategy_type = Column(Enum(StrategyType), nullable=False)
    status = Column(Enum(StrategyStatus), default=StrategyStatus.IDLE)

    # Trading pair
    market = Column(String(20), nullable=False)  # e.g., "KRW-BTC"

    # Strategy parameters (JSON stored as text)
    parameters = Column(Text, nullable=False, default="{}")

    # Risk management
    max_investment = Column(Float, nullable=False, default=0)
    stop_loss_pct = Column(Float, nullable=True)
    take_profit_pct = Column(Float, nullable=True)
    max_daily_trades = Column(Integer, nullable=True)

    # Performance
    total_profit = Column(Float, default=0)
    total_trades = Column(Integer, default=0)
    win_rate = Column(Float, default=0)

    is_active = Column(Boolean, default=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    stopped_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    user = relationship("User", back_populates="strategies")
    orders = relationship("Order", back_populates="strategy", cascade="all, delete-orphan")
    trades = relationship("Trade", back_populates="strategy", cascade="all, delete-orphan")
