from app.services.strategies.base import BaseStrategy
from app.services.strategies.grid import GridStrategy
from app.services.strategies.dca import DCAStrategy
from app.services.strategies.trend import TrendFollowingStrategy
from app.services.strategies.scalping import ScalpingStrategy
from app.services.strategies.ai_strategy import AIStrategy

STRATEGY_MAP = {
    "grid": GridStrategy,
    "dca": DCAStrategy,
    "trend": TrendFollowingStrategy,
    "scalping": ScalpingStrategy,
    "ai": AIStrategy,
}

__all__ = [
    "BaseStrategy",
    "GridStrategy",
    "DCAStrategy",
    "TrendFollowingStrategy",
    "ScalpingStrategy",
    "AIStrategy",
    "STRATEGY_MAP",
]
