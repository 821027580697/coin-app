"""Scalping Strategy.

Short-term trades using Bollinger Bands and volume spikes.
"""
import numpy as np
from app.services.strategies.base import BaseStrategy, Signal


def calculate_bollinger_bands(prices: list[float], period: int = 20, std_mult: float = 2.0):
    if len(prices) < period:
        return None, None, None
    recent = prices[-period:]
    sma = np.mean(recent)
    std = np.std(recent)
    upper = sma + std_mult * std
    lower = sma - std_mult * std
    return upper, sma, lower


class ScalpingStrategy(BaseStrategy):
    def validate_params(self) -> bool:
        return "amount_per_trade" in self.params

    async def analyze(self, candles: list[dict], ticker: dict) -> Signal:
        profit_target = self.params.get("profit_target_pct", 0.5)
        stop_loss = self.params.get("stop_loss_pct", 0.3)
        bb_period = self.params.get("bb_period", 20)
        bb_std = self.params.get("bb_std", 2.0)
        amount = self.params.get("amount_per_trade", 0)

        current_price = ticker.get("trade_price", 0)
        if current_price <= 0 or len(candles) < bb_period:
            return Signal(action="hold", market=self.market, reason="데이터 부족")

        close_prices = [c.get("trade_price", 0) for c in reversed(candles)]
        volumes = [c.get("candle_acc_trade_volume", 0) for c in reversed(candles)]

        upper, middle, lower = calculate_bollinger_bands(close_prices, bb_period, bb_std)
        if upper is None:
            return Signal(action="hold", market=self.market, reason="볼린저 밴드 계산 불가")

        # Volume spike detection
        avg_volume = np.mean(volumes[-20:]) if len(volumes) >= 20 else np.mean(volumes)
        current_volume = volumes[-1] if volumes else 0
        volume_spike = current_volume > avg_volume * 1.5

        volume = amount / current_price if amount > 0 else 0

        # Buy signal: price touches lower band with volume spike
        if current_price <= lower and volume_spike:
            return Signal(
                action="buy",
                market=self.market,
                price=current_price,
                volume=volume,
                confidence=0.7,
                reason=f"볼린저 하단 터치 + 거래량 급증 (하단: {lower:,.0f}, 현재: {current_price:,.0f})",
            )

        # Buy signal: price near lower band
        if current_price <= lower * 1.002:
            return Signal(
                action="buy",
                market=self.market,
                price=current_price,
                volume=volume,
                confidence=0.6,
                reason=f"볼린저 하단 근접 (하단: {lower:,.0f})",
            )

        # Sell signal: price touches upper band
        if current_price >= upper * 0.998:
            return Signal(
                action="sell",
                market=self.market,
                price=current_price,
                volume=volume,
                confidence=0.7,
                reason=f"볼린저 상단 도달 (상단: {upper:,.0f}, 현재: {current_price:,.0f})",
            )

        return Signal(
            action="hold",
            market=self.market,
            reason=f"스캘핑 대기 (BB: {lower:,.0f} ~ {upper:,.0f}, 현재: {current_price:,.0f})",
        )
