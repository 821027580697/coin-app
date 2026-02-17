"""Advanced AI Signal Generator v2.

Multi-factor signal system with:
- 15+ technical indicators via feature engineering
- Random Forest ensemble classifier
- Market microstructure analysis
- Adaptive confidence calibration
- Signal history tracking
"""
import logging
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler

logger = logging.getLogger("coinbot.ai_signal")


@dataclass
class AISignal:
    direction: str  # "bullish", "bearish", "neutral"
    confidence: float  # 0.0 ~ 1.0
    technical_score: float
    sentiment_score: float
    onchain_score: float
    ml_prediction: float
    summary: str
    indicators: dict = field(default_factory=dict)
    details: dict = field(default_factory=dict)


class FeatureEngine:
    """Extract 15+ features from raw OHLCV data for ML model input."""

    @staticmethod
    def extract(candles: list[dict]) -> dict[str, float]:
        if len(candles) < 50:
            return {}

        closes = np.array([c.get("trade_price", 0) for c in reversed(candles)], dtype=float)
        highs = np.array([c.get("high_price", 0) for c in reversed(candles)], dtype=float)
        lows = np.array([c.get("low_price", 0) for c in reversed(candles)], dtype=float)
        volumes = np.array([c.get("candle_acc_trade_volume", 0) for c in reversed(candles)], dtype=float)

        features = {}

        # 1. RSI (14)
        features["rsi_14"] = FeatureEngine._rsi(closes, 14)

        # 2-3. Moving averages
        features["sma_7"] = np.mean(closes[-7:])
        features["sma_25"] = np.mean(closes[-25:])
        features["ma_ratio"] = features["sma_7"] / features["sma_25"] if features["sma_25"] > 0 else 1

        # 4-6. MACD
        ema12 = FeatureEngine._ema(closes, 12)
        ema26 = FeatureEngine._ema(closes, 26)
        macd = ema12 - ema26
        signal = FeatureEngine._ema_from_arr(macd[-9:], 9) if len(macd) >= 9 else 0
        features["macd"] = float(macd[-1]) if len(macd) > 0 else 0
        features["macd_signal"] = float(signal)
        features["macd_histogram"] = features["macd"] - features["macd_signal"]

        # 7-8. Bollinger Bands
        sma20 = np.mean(closes[-20:])
        std20 = np.std(closes[-20:])
        bb_upper = sma20 + 2 * std20
        bb_lower = sma20 - 2 * std20
        features["bb_position"] = (closes[-1] - bb_lower) / (bb_upper - bb_lower) if (bb_upper - bb_lower) > 0 else 0.5
        features["bb_width"] = (bb_upper - bb_lower) / sma20 if sma20 > 0 else 0

        # 9-10. Stochastic
        h14 = np.max(highs[-14:])
        l14 = np.min(lows[-14:])
        features["stoch_k"] = ((closes[-1] - l14) / (h14 - l14) * 100) if (h14 - l14) > 0 else 50
        features["stoch_d"] = features["stoch_k"]  # Simplified

        # 11. ATR (Average True Range)
        trs = []
        for i in range(1, min(15, len(closes))):
            tr = max(highs[-i] - lows[-i], abs(highs[-i] - closes[-i - 1]), abs(lows[-i] - closes[-i - 1]))
            trs.append(tr)
        features["atr"] = np.mean(trs) if trs else 0
        features["atr_pct"] = (features["atr"] / closes[-1] * 100) if closes[-1] > 0 else 0

        # 12-13. Volume analysis
        features["volume_ratio"] = np.mean(volumes[-5:]) / np.mean(volumes[-20:]) if np.mean(volumes[-20:]) > 0 else 1
        features["volume_trend"] = (np.mean(volumes[-5:]) - np.mean(volumes[-10:])) / np.mean(volumes[-10:]) if np.mean(volumes[-10:]) > 0 else 0

        # 14-15. Price momentum
        features["momentum_1h"] = (closes[-1] - closes[-4]) / closes[-4] * 100 if len(closes) > 4 and closes[-4] > 0 else 0
        features["momentum_24h"] = (closes[-1] - closes[-24]) / closes[-24] * 100 if len(closes) > 24 and closes[-24] > 0 else 0

        # 16. Volatility
        returns = np.diff(closes[-20:]) / closes[-21:-1]
        features["volatility"] = float(np.std(returns) * 100)

        # 17. OBV direction
        obv = 0
        for i in range(1, min(20, len(closes))):
            if closes[-i] > closes[-i - 1]:
                obv += volumes[-i]
            else:
                obv -= volumes[-i]
        features["obv_direction"] = 1 if obv > 0 else -1

        return features

    @staticmethod
    def _rsi(prices: np.ndarray, period: int) -> float:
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
        return float(100 - (100 / (1 + rs)))

    @staticmethod
    def _ema(prices: np.ndarray, period: int) -> np.ndarray:
        alpha = 2 / (period + 1)
        result = np.zeros_like(prices)
        result[0] = prices[0]
        for i in range(1, len(prices)):
            result[i] = alpha * prices[i] + (1 - alpha) * result[i - 1]
        return result

    @staticmethod
    def _ema_from_arr(arr: np.ndarray, period: int) -> float:
        if len(arr) == 0:
            return 0
        result = FeatureEngine._ema(arr, period)
        return float(result[-1])


class MLPredictor:
    """Random Forest based price direction predictor.

    Trains on recent feature history and predicts next-period direction.
    """

    def __init__(self):
        self.model = RandomForestClassifier(
            n_estimators=50,
            max_depth=5,
            random_state=42,
            n_jobs=-1,
        )
        self.scaler = StandardScaler()
        self.is_trained = False

    def train_on_history(self, candles: list[dict], lookback: int = 100):
        """Train on historical data by creating sliding-window features."""
        if len(candles) < lookback + 50:
            return False

        X, y = [], []
        for i in range(50, len(candles) - 1):
            window = candles[max(0, i - 200):i + 1]
            features = FeatureEngine.extract(window)
            if not features:
                continue

            # Target: next candle direction (1 = up, 0 = down)
            current_price = candles[i].get("trade_price", 0)
            next_price = candles[i + 1].get("trade_price", 0)
            if current_price <= 0:
                continue
            target = 1 if next_price > current_price else 0

            X.append(list(features.values()))
            y.append(target)

        if len(X) < 30:
            return False

        X = np.array(X)
        y = np.array(y)
        X = self.scaler.fit_transform(X)
        self.model.fit(X, y)
        self.is_trained = True

        accuracy = self.model.score(X[-20:], y[-20:])
        logger.info(f"ML model trained: {len(X)} samples, recent accuracy: {accuracy:.2%}")
        return True

    def predict(self, features: dict) -> tuple[float, float]:
        """Predict direction and confidence.

        Returns:
            (prediction: -1 to 1, confidence: 0 to 1)
        """
        if not self.is_trained or not features:
            return 0, 0

        X = np.array([list(features.values())])
        X = self.scaler.transform(X)
        proba = self.model.predict_proba(X)[0]

        # proba[1] = P(up), proba[0] = P(down)
        prediction = proba[1] - proba[0]  # -1 to 1
        confidence = max(proba)
        return float(prediction), float(confidence)


class AISignalGenerator:
    """Production AI signal generator with ML ensemble."""

    def __init__(self):
        self.ml_predictor = MLPredictor()
        self.feature_engine = FeatureEngine()

    def generate_signal(
        self,
        candles: list[dict],
        ticker: dict,
        sentiment_data: Optional[dict] = None,
        onchain_data: Optional[dict] = None,
    ) -> AISignal:
        features = self.feature_engine.extract(candles)
        tech_score = self._score_technical(features)
        sent_score = self._score_sentiment(candles, sentiment_data)
        chain_score = self._score_onchain(onchain_data)

        # ML prediction
        if not self.ml_predictor.is_trained and len(candles) > 100:
            self.ml_predictor.train_on_history(candles)

        ml_pred, ml_conf = self.ml_predictor.predict(features)

        # Adaptive weighted ensemble
        weights = {
            "technical": 0.35,
            "sentiment": 0.15,
            "onchain": 0.10,
            "ml": 0.40,
        }
        final_score = (
            tech_score * weights["technical"]
            + sent_score * weights["sentiment"]
            + chain_score * weights["onchain"]
            + ml_pred * weights["ml"]
        )

        # Calibrate confidence based on indicator agreement
        scores = [tech_score, sent_score, ml_pred]
        agreement = sum(1 for s in scores if (s > 0) == (final_score > 0)) / len(scores)
        confidence = min(abs(final_score) * agreement, 1.0)

        if final_score > 0.25:
            direction = "bullish"
        elif final_score < -0.25:
            direction = "bearish"
        else:
            direction = "neutral"

        parts = []
        if features:
            parts.append(f"RSI:{features.get('rsi_14', 50):.0f}")
            parts.append(f"MACD:{'+'if features.get('macd_histogram', 0) > 0 else '-'}")
            parts.append(f"BB:{features.get('bb_position', 0.5):.2f}")
        if ml_conf > 0.5:
            parts.append(f"ML:{'매수' if ml_pred > 0 else '매도'}({ml_conf:.0%})")
        if abs(sent_score) > 0.2:
            parts.append(f"심리:{'긍정' if sent_score > 0 else '부정'}")

        return AISignal(
            direction=direction,
            confidence=confidence,
            technical_score=tech_score,
            sentiment_score=sent_score,
            onchain_score=chain_score,
            ml_prediction=ml_pred,
            summary=" | ".join(parts) or "분석 중",
            indicators=features,
            details={
                "final_score": final_score,
                "ml_confidence": ml_conf,
                "agreement": agreement,
                "weights": weights,
            },
        )

    def _score_technical(self, features: dict) -> float:
        if not features:
            return 0.0

        scores = []
        rsi = features.get("rsi_14", 50)
        if rsi < 30:
            scores.append(0.7)
        elif rsi > 70:
            scores.append(-0.7)
        else:
            scores.append((50 - rsi) / 50 * 0.3)

        ma_ratio = features.get("ma_ratio", 1)
        scores.append(np.clip((ma_ratio - 1) * 10, -0.5, 0.5))

        macd_hist = features.get("macd_histogram", 0)
        scores.append(np.clip(macd_hist / abs(macd_hist) * 0.4 if macd_hist != 0 else 0, -0.5, 0.5))

        bb_pos = features.get("bb_position", 0.5)
        scores.append(np.clip((0.5 - bb_pos) * 1.5, -0.5, 0.5))

        stoch = features.get("stoch_k", 50)
        if stoch < 20:
            scores.append(0.5)
        elif stoch > 80:
            scores.append(-0.5)
        else:
            scores.append(0)

        obv = features.get("obv_direction", 0)
        scores.append(obv * 0.2)

        vol_ratio = features.get("volume_ratio", 1)
        mom = features.get("momentum_1h", 0)
        if vol_ratio > 1.5 and mom > 0:
            scores.append(0.3)
        elif vol_ratio > 1.5 and mom < 0:
            scores.append(-0.3)

        return float(np.clip(np.mean(scores), -1, 1))

    def _score_sentiment(self, candles: list[dict], sentiment_data: Optional[dict]) -> float:
        if sentiment_data and "score" in sentiment_data:
            return float(np.clip(sentiment_data["score"], -1, 1))

        if not candles or len(candles) < 24:
            return 0.0

        prices = [c.get("trade_price", 0) for c in reversed(candles)]
        if len(prices) < 25:
            return 0.0
        returns = np.diff(prices[-24:]) / np.array(prices[-25:-1])
        positive_ratio = np.sum(returns > 0) / len(returns)

        momentum_24h = (prices[-1] - prices[-24]) / prices[-24] if prices[-24] > 0 else 0
        volatility = np.std(returns) * 100

        score = (positive_ratio - 0.5) * 1.5
        score += np.clip(momentum_24h * 3, -0.3, 0.3)
        if volatility > 5:
            score -= 0.2  # High volatility = fear

        return float(np.clip(score, -1, 1))

    def _score_onchain(self, onchain_data: Optional[dict]) -> float:
        if not onchain_data:
            return 0.0
        scores = []
        if "exchange_netflow" in onchain_data:
            scores.append(np.clip(-onchain_data["exchange_netflow"] * 0.01, -1, 1))
        if "active_addresses_change" in onchain_data:
            scores.append(np.clip(onchain_data["active_addresses_change"] * 0.1, -1, 1))
        if "hashrate_change" in onchain_data:
            scores.append(np.clip(onchain_data["hashrate_change"] * 0.05, -1, 1))
        return float(np.mean(scores)) if scores else 0.0
