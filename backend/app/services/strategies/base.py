"""Base strategy interface."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class Signal:
    action: str  # "buy", "sell", "hold"
    market: str
    price: Optional[float] = None
    volume: Optional[float] = None
    confidence: float = 0.0
    reason: str = ""


class BaseStrategy(ABC):
    def __init__(self, params: dict, market: str):
        self.params = params
        self.market = market

    @abstractmethod
    async def analyze(self, candles: list[dict], ticker: dict) -> Signal:
        """Analyze market data and return a trading signal."""
        pass

    @abstractmethod
    def validate_params(self) -> bool:
        """Validate strategy parameters."""
        pass
