from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class GridParams(BaseModel):
    upper_price: float
    lower_price: float
    grid_count: int
    amount_per_grid: float


class DCAParams(BaseModel):
    interval_hours: float
    amount_per_buy: float
    max_total_investment: float
    price_drop_trigger_pct: Optional[float] = None


class TrendParams(BaseModel):
    short_ma_period: int = 7
    long_ma_period: int = 25
    rsi_period: int = 14
    rsi_overbought: float = 70
    rsi_oversold: float = 30
    amount_per_trade: float = 0


class ScalpingParams(BaseModel):
    profit_target_pct: float = 0.5
    stop_loss_pct: float = 0.3
    max_hold_minutes: int = 30
    amount_per_trade: float = 0
    bb_period: int = 20
    bb_std: float = 2.0


class AIParams(BaseModel):
    confidence_threshold: float = 0.7
    amount_per_trade: float = 0
    use_technical: bool = True
    use_sentiment: bool = True
    use_onchain: bool = False


class StrategyCreate(BaseModel):
    name: str
    strategy_type: str  # grid, dca, trend, scalping, ai
    market: str
    api_key_id: Optional[int] = None
    parameters: str = "{}"  # JSON string
    max_investment: float = 0
    stop_loss_pct: Optional[float] = None
    take_profit_pct: Optional[float] = None
    max_daily_trades: Optional[int] = None


class StrategyUpdate(BaseModel):
    name: Optional[str] = None
    parameters: Optional[str] = None
    max_investment: Optional[float] = None
    stop_loss_pct: Optional[float] = None
    take_profit_pct: Optional[float] = None
    max_daily_trades: Optional[int] = None


class StrategyResponse(BaseModel):
    id: int
    name: str
    strategy_type: str
    status: str
    market: str
    parameters: str
    max_investment: float
    stop_loss_pct: Optional[float]
    take_profit_pct: Optional[float]
    total_profit: float
    total_trades: int
    win_rate: float
    is_active: bool
    started_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True
