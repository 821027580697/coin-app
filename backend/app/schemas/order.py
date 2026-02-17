from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class OrderCreate(BaseModel):
    market: str
    side: str  # buy, sell
    order_type: str = "limit"  # limit, market
    price: Optional[float] = None
    volume: float
    strategy_id: Optional[int] = None


class OrderResponse(BaseModel):
    id: int
    upbit_order_id: Optional[str]
    market: str
    side: str
    order_type: str
    price: Optional[float]
    volume: float
    executed_volume: float
    avg_price: Optional[float]
    status: str
    fee: float
    created_at: datetime
    executed_at: Optional[datetime]

    class Config:
        from_attributes = True


class TradeResponse(BaseModel):
    id: int
    market: str
    side: str
    price: float
    volume: float
    total_krw: float
    fee: float
    profit_loss: Optional[float]
    profit_loss_pct: Optional[float]
    executed_at: datetime

    class Config:
        from_attributes = True
