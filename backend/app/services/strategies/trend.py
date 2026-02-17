"""Trend Following Strategy.

Uses moving average crossovers and RSI for trend detection.
"""
import numpy as np
from app.services.strategies.base import BaseStrategy, Signal


def calculate_sma(prices: list[float], period: int) -> float:
    if len(prices) < period:
        return 0
    return np.mean(prices[-period:])


def calculate_rsi(prices: list[float], period: int = 14) -> float:
    if len(prices) < period + 1:
        return 50
    deltas = np.diff(prices[-(period + 1):])
    gains = np.where(deltas > 0, deltas, 0)
    losses = np.where(deltas < 0, -deltas, 0)
    avg_gain = np.mean(gains)
    avg_loss = np.mean(losses)
    if avg_loss == 0:
        return 100
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


class TrendFollowingStrategy(BaseStrategy):
    def validate_params(self) -> bool:
        return "amount_per_trade" in self.params

    async def analyze(self, candles: list[dict], ticker: dict) -> Signal:
        short_period = self.params.get("short_ma_period", 7)
        long_period = self.params.get("long_ma_period", 25)
        rsi_period = self.params.get("rsi_period", 14)
        rsi_overbought = self.params.get("rsi_overbought", 70)
        rsi_oversold = self.params.get("rsi_oversold", 30)
        amount = self.params.get("amount_per_trade", 0)

        current_price = ticker.get("trade_price", 0)
        if current_price <= 0 or len(candles) < long_period + 1:
            return Signal(action="hold", market=self.market, reason="데이터 부족")

        close_prices = [c.get("trade_price", 0) for c in reversed(candles)]

        short_ma = calculate_sma(close_prices, short_period)
        long_ma = calculate_sma(close_prices, long_period)
        rsi = calculate_rsi(close_prices, rsi_period)

        prev_closes = close_prices[:-1]
        prev_short = calculate_sma(prev_closes, short_period)
        prev_long = calculate_sma(prev_closes, long_period)

        volume = amount / current_price if amount > 0 else 0

        # Golden cross + RSI not overbought
        if prev_short <= prev_long and short_ma > long_ma and rsi < rsi_overbought:
            return Signal(
                action="buy",
                market=self.market,
                price=current_price,
                volume=volume,
                confidence=0.75,
                reason=f"골든크로스 발생 (MA{short_period}: {short_ma:,.0f}, MA{long_period}: {long_ma:,.0f}, RSI: {rsi:.1f})",
            )

        # Death cross + RSI not oversold
        if prev_short >= prev_long and short_ma < long_ma and rsi > rsi_oversold:
            return Signal(
                action="sell",
                market=self.market,
                price=current_price,
                volume=volume,
                confidence=0.75,
                reason=f"데드크로스 발생 (MA{short_period}: {short_ma:,.0f}, MA{long_period}: {long_ma:,.0f}, RSI: {rsi:.1f})",
            )

        # RSI extremes
        if rsi <= rsi_oversold:
            return Signal(
                action="buy",
                market=self.market,
                price=current_price,
                volume=volume,
                confidence=0.6,
                reason=f"RSI 과매도 ({rsi:.1f})",
            )

        if rsi >= rsi_overbought:
            return Signal(
                action="sell",
                market=self.market,
                price=current_price,
                volume=volume,
                confidence=0.6,
                reason=f"RSI 과매수 ({rsi:.1f})",
            )

        return Signal(
            action="hold",
            market=self.market,
            reason=f"추세 대기 (MA{short_period}: {short_ma:,.0f}, MA{long_period}: {long_ma:,.0f}, RSI: {rsi:.1f})",
        )
