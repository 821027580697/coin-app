"""AI-based Trading Strategy.

Combines technical indicators, market sentiment, and on-chain data
to generate trading signals using ensemble scoring.
"""
import numpy as np
from app.services.strategies.base import BaseStrategy, Signal


def calculate_macd(prices: list[float], fast: int = 12, slow: int = 26, signal: int = 9):
    if len(prices) < slow + signal:
        return 0, 0, 0
    prices_arr = np.array(prices)

    def ema(data, period):
        weights = np.exp(np.linspace(-1., 0., period))
        weights /= weights.sum()
        return np.convolve(data, weights, mode="full")[:len(data)]

    fast_ema = ema(prices_arr, fast)
    slow_ema = ema(prices_arr, slow)
    macd_line = fast_ema - slow_ema
    signal_line = ema(macd_line, signal)
    histogram = macd_line - signal_line
    return macd_line[-1], signal_line[-1], histogram[-1]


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


def calculate_stochastic(highs, lows, closes, period=14):
    if len(closes) < period:
        return 50, 50
    recent_highs = highs[-period:]
    recent_lows = lows[-period:]
    highest = max(recent_highs)
    lowest = min(recent_lows)
    if highest == lowest:
        return 50, 50
    k = ((closes[-1] - lowest) / (highest - lowest)) * 100
    d = np.mean([k])  # Simplified
    return k, d


class AIStrategy(BaseStrategy):
    def validate_params(self) -> bool:
        return "amount_per_trade" in self.params

    async def analyze(self, candles: list[dict], ticker: dict) -> Signal:
        confidence_threshold = self.params.get("confidence_threshold", 0.7)
        amount = self.params.get("amount_per_trade", 0)
        use_technical = self.params.get("use_technical", True)
        use_sentiment = self.params.get("use_sentiment", True)

        current_price = ticker.get("trade_price", 0)
        if current_price <= 0 or len(candles) < 30:
            return Signal(action="hold", market=self.market, reason="데이터 부족")

        close_prices = [c.get("trade_price", 0) for c in reversed(candles)]
        high_prices = [c.get("high_price", 0) for c in reversed(candles)]
        low_prices = [c.get("low_price", 0) for c in reversed(candles)]
        volumes = [c.get("candle_acc_trade_volume", 0) for c in reversed(candles)]

        scores = []
        reasons = []

        if use_technical:
            # RSI
            rsi = calculate_rsi(close_prices)
            if rsi < 30:
                scores.append(0.8)
                reasons.append(f"RSI 과매도({rsi:.1f})")
            elif rsi > 70:
                scores.append(-0.8)
                reasons.append(f"RSI 과매수({rsi:.1f})")
            else:
                scores.append((50 - rsi) / 50 * 0.3)

            # MACD
            macd, signal, hist = calculate_macd(close_prices)
            if hist > 0 and macd > signal:
                scores.append(0.6)
                reasons.append("MACD 상승세")
            elif hist < 0 and macd < signal:
                scores.append(-0.6)
                reasons.append("MACD 하락세")
            else:
                scores.append(0)

            # Stochastic
            k, d = calculate_stochastic(high_prices, low_prices, close_prices)
            if k < 20:
                scores.append(0.5)
                reasons.append(f"스토캐스틱 과매도({k:.1f})")
            elif k > 80:
                scores.append(-0.5)
                reasons.append(f"스토캐스틱 과매수({k:.1f})")
            else:
                scores.append(0)

            # Volume trend
            if len(volumes) >= 20:
                recent_vol = np.mean(volumes[-5:])
                avg_vol = np.mean(volumes[-20:])
                if recent_vol > avg_vol * 1.5:
                    # Volume increase in direction of price move
                    price_change = (close_prices[-1] - close_prices[-5]) / close_prices[-5]
                    if price_change > 0:
                        scores.append(0.4)
                        reasons.append("거래량 증가 + 상승")
                    else:
                        scores.append(-0.4)
                        reasons.append("거래량 증가 + 하락")

        if use_sentiment:
            # Price momentum as sentiment proxy
            if len(close_prices) >= 24:
                momentum_24h = (close_prices[-1] - close_prices[-24]) / close_prices[-24]
                momentum_score = np.clip(momentum_24h * 5, -0.5, 0.5)
                scores.append(momentum_score)
                reasons.append(f"24시간 모멘텀: {momentum_24h*100:.1f}%")

            # Fear/greed approximation from volatility
            if len(close_prices) >= 20:
                returns = np.diff(close_prices[-20:]) / close_prices[-21:-1]
                volatility = np.std(returns) * 100
                if volatility > 5:
                    scores.append(-0.3)
                    reasons.append(f"높은 변동성({volatility:.1f}%)")
                elif volatility < 1:
                    scores.append(0.2)
                    reasons.append(f"낮은 변동성({volatility:.1f}%)")

        if not scores:
            return Signal(action="hold", market=self.market, reason="분석 데이터 부족")

        # Ensemble score
        avg_score = np.mean(scores)
        confidence = min(abs(avg_score), 1.0)
        volume = amount / current_price if amount > 0 else 0
        reason_str = " | ".join(reasons)

        if avg_score > 0 and confidence >= confidence_threshold:
            return Signal(
                action="buy",
                market=self.market,
                price=current_price,
                volume=volume,
                confidence=confidence,
                reason=f"AI 매수 신호 (점수: {avg_score:.2f}) - {reason_str}",
            )
        elif avg_score < 0 and confidence >= confidence_threshold:
            return Signal(
                action="sell",
                market=self.market,
                price=current_price,
                volume=volume,
                confidence=confidence,
                reason=f"AI 매도 신호 (점수: {avg_score:.2f}) - {reason_str}",
            )

        return Signal(
            action="hold",
            market=self.market,
            confidence=confidence,
            reason=f"AI 관망 (점수: {avg_score:.2f}, 임계값: {confidence_threshold}) - {reason_str}",
        )
