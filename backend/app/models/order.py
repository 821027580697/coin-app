from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, DateTime, Float, ForeignKey, Enum,
)
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class OrderSide(str, enum.Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(str, enum.Enum):
    LIMIT = "limit"
    MARKET = "market"


class OrderStatus(str, enum.Enum):
    PENDING = "pending"
    PLACED = "placed"
    FILLED = "filled"
    PARTIALLY_FILLED = "partially_filled"
    CANCELLED = "cancelled"
    FAILED = "failed"


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    strategy_id = Column(Integer, ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True)

    # Upbit order info
    upbit_order_id = Column(String(100), nullable=True, index=True)
    market = Column(String(20), nullable=False)
    side = Column(Enum(OrderSide), nullable=False)
    order_type = Column(Enum(OrderType), nullable=False)

    # Pricing
    price = Column(Float, nullable=True)  # null for market orders
    volume = Column(Float, nullable=False)
    executed_volume = Column(Float, default=0)
    avg_price = Column(Float, nullable=True)

    # Status
    status = Column(Enum(OrderStatus), default=OrderStatus.PENDING)

    # Fees
    fee = Column(Float, default=0)
    fee_currency = Column(String(10), default="KRW")

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    executed_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="orders")
    strategy = relationship("Strategy", back_populates="orders")
