"""Dollar Cost Averaging (DCA) Strategy.

Buys at regular intervals or on price dips to reduce average entry price.
"""
import time
from app.services.strategies.base import BaseStrategy, Signal


class DCAStrategy(BaseStrategy):
    def __init__(self, params: dict, market: str):
        super().__init__(params, market)
        self.last_buy_time = 0

    def validate_params(self) -> bool:
        required = ["interval_hours", "amount_per_buy", "max_total_investment"]
        return all(k in self.params for k in required)

    async def analyze(self, candles: list[dict], ticker: dict) -> Signal:
        interval_hours = self.params["interval_hours"]
        amount_per_buy = self.params["amount_per_buy"]
        price_drop_trigger = self.params.get("price_drop_trigger_pct")

        current_price = ticker.get("trade_price", 0)
        if current_price <= 0:
            return Signal(action="hold", market=self.market, reason="유효하지 않은 가격")

        now = time.time()
        hours_since_last = (now - self.last_buy_time) / 3600

        # Time-based DCA
        if hours_since_last >= interval_hours:
            volume = amount_per_buy / current_price
            self.last_buy_time = now
            return Signal(
                action="buy",
                market=self.market,
                price=current_price,
                volume=volume,
                confidence=0.7,
                reason=f"정기 매수 ({interval_hours}시간 간격)",
            )

        # Dip-based DCA
        if price_drop_trigger and len(candles) > 1:
            recent_high = max(c.get("high_price", 0) for c in candles[:24])
            if recent_high > 0:
                drop_pct = ((recent_high - current_price) / recent_high) * 100
                if drop_pct >= price_drop_trigger:
                    volume = amount_per_buy / current_price
                    self.last_buy_time = now
                    return Signal(
                        action="buy",
                        market=self.market,
                        price=current_price,
                        volume=volume,
                        confidence=0.8,
                        reason=f"급락 매수: 최근 고점 대비 {drop_pct:.1f}% 하락",
                    )

        return Signal(
            action="hold",
            market=self.market,
            reason=f"다음 매수까지 {interval_hours - hours_since_last:.1f}시간 남음",
        )
