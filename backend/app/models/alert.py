from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, Float, ForeignKey, Enum, Text,
)
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class AlertType(str, enum.Enum):
    PRICE_ABOVE = "price_above"
    PRICE_BELOW = "price_below"
    TRADE_EXECUTED = "trade_executed"
    STRATEGY_STATUS = "strategy_status"
    RISK_WARNING = "risk_warning"
    AI_SIGNAL = "ai_signal"
    SYSTEM = "system"


class AlertChannel(str, enum.Enum):
    TELEGRAM = "telegram"
    KAKAO = "kakao"
    WEB = "web"
    ALL = "all"


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    alert_type = Column(Enum(AlertType), nullable=False)
    channel = Column(Enum(AlertChannel), default=AlertChannel.WEB)

    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)

    # For price alerts
    market = Column(String(20), nullable=True)
    target_price = Column(Float, nullable=True)

    is_read = Column(Boolean, default=False)
    is_sent = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    triggered_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="alerts")
