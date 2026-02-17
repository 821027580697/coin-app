"""AI Signal Generator.

Combines technical analysis, market sentiment estimation,
and on-chain data approximation for comprehensive signal generation.
"""
import numpy as np
from dataclasses import dataclass
from typing import Optional


@dataclass
class AISignal:
    direction: str  # "bullish", "bearish", "neutral"
    confidence: float  # 0.0 ~ 1.0
    technical_score: float
    sentiment_score: float
    onchain_score: float
    summary: str
    details: dict


class AISignalGenerator:
    """Multi-factor AI signal generator."""

    def generate_signal(
        self,
        candles: list[dict],
        ticker: dict,
        sentiment_data: Optional[dict] = None,
        onchain_data: Optional[dict] = None,
    ) -> AISignal:
        tech_score = self._analyze_technical(candles, ticker)
        sent_score = self._analyze_sentiment(candles, sentiment_data)
        chain_score = self._analyze_onchain(onchain_data)

        # Weighted ensemble
        weights = {"technical": 0.5, "sentiment": 0.3, "onchain": 0.2}
        final_score = (
            tech_score * weights["technical"]
            + sent_score * weights["sentiment"]
            + chain_score * weights["onchain"]
        )

        if final_score > 0.3:
            direction = "bullish"
        elif final_score < -0.3:
            direction = "bearish"
        else:
            direction = "neutral"

        confidence = min(abs(final_score), 1.0)

        summary_parts = []
        if abs(tech_score) > 0.3:
            summary_parts.append(f"기술적 {'상승' if tech_score > 0 else '하락'} ({tech_score:.2f})")
        if abs(sent_score) > 0.3:
            summary_parts.append(f"심리 {'긍정' if sent_score > 0 else '부정'} ({sent_score:.2f})")
        if abs(chain_score) > 0.3:
            summary_parts.append(f"온체인 {'긍정' if chain_score > 0 else '부정'} ({chain_score:.2f})")

        return AISignal(
            direction=direction,
            confidence=confidence,
            technical_score=tech_score,
            sentiment_score=sent_score,
            onchain_score=chain_score,
            summary=" | ".join(summary_parts) or "신호 없음",
            details={
                "final_score": final_score,
                "weights": weights,
            },
        )

    def _analyze_technical(self, candles: list[dict], ticker: dict) -> float:
        """Technical analysis scoring from -1 to 1."""
        if not candles or len(candles) < 26:
            return 0.0

        prices = [c.get("trade_price", 0) for c in reversed(candles)]
        scores = []

        # MA crossover
        ma7 = np.mean(prices[-7:])
        ma25 = np.mean(prices[-25:])
        if ma7 > ma25:
            scores.append(0.5)
        else:
            scores.append(-0.5)

        # RSI
        if len(prices) > 14:
            deltas = np.diff(prices[-15:])
            gains = np.where(deltas > 0, deltas, 0)
            losses = np.where(deltas < 0, -deltas, 0)
            avg_gain = np.mean(gains)
            avg_loss = np.mean(losses)
            if avg_loss > 0:
                rs = avg_gain / avg_loss
                rsi = 100 - (100 / (1 + rs))
            else:
                rsi = 100
            rsi_score = (50 - rsi) / 50
            scores.append(np.clip(rsi_score, -1, 1))

        # Price momentum
        if len(prices) >= 24:
            momentum = (prices[-1] - prices[-24]) / prices[-24]
            scores.append(np.clip(momentum * 10, -1, 1))

        # Volume analysis
        volumes = [c.get("candle_acc_trade_volume", 0) for c in reversed(candles)]
        if len(volumes) >= 20:
            recent_vol = np.mean(volumes[-5:])
            avg_vol = np.mean(volumes[-20:])
            if avg_vol > 0:
                vol_ratio = recent_vol / avg_vol
                price_dir = 1 if prices[-1] > prices[-5] else -1
                scores.append(np.clip((vol_ratio - 1) * price_dir * 0.5, -0.5, 0.5))

        return float(np.mean(scores)) if scores else 0.0

    def _analyze_sentiment(self, candles: list[dict], sentiment_data: Optional[dict]) -> float:
        """Market sentiment scoring from -1 to 1."""
        if sentiment_data:
            return np.clip(sentiment_data.get("score", 0), -1, 1)

        # Fallback: derive sentiment from price action
        if not candles or len(candles) < 24:
            return 0.0

        prices = [c.get("trade_price", 0) for c in reversed(candles)]
        returns = np.diff(prices[-24:]) / prices[-25:-1]
        positive_ratio = np.sum(returns > 0) / len(returns)
        return float((positive_ratio - 0.5) * 2)

    def _analyze_onchain(self, onchain_data: Optional[dict]) -> float:
        """On-chain data scoring from -1 to 1."""
        if not onchain_data:
            return 0.0

        scores = []
        # Exchange net flow (negative = bullish, coins leaving exchanges)
        if "exchange_netflow" in onchain_data:
            flow = onchain_data["exchange_netflow"]
            scores.append(np.clip(-flow * 0.01, -1, 1))

        # Active addresses trend
        if "active_addresses_change" in onchain_data:
            change = onchain_data["active_addresses_change"]
            scores.append(np.clip(change * 0.1, -1, 1))

        # Hash rate trend (for PoW coins)
        if "hashrate_change" in onchain_data:
            change = onchain_data["hashrate_change"]
            scores.append(np.clip(change * 0.05, -1, 1))

        return float(np.mean(scores)) if scores else 0.0
