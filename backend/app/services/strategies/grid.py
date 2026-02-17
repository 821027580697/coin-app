"""Grid Trading Strategy.

Places buy/sell orders at fixed price intervals within a range.
Profits from price oscillation in a sideways market.
"""
from app.services.strategies.base import BaseStrategy, Signal


class GridStrategy(BaseStrategy):
    def validate_params(self) -> bool:
        required = ["upper_price", "lower_price", "grid_count", "amount_per_grid"]
        return all(k in self.params for k in required)

    async def analyze(self, candles: list[dict], ticker: dict) -> Signal:
        upper = self.params["upper_price"]
        lower = self.params["lower_price"]
        grid_count = self.params["grid_count"]
        amount_per_grid = self.params["amount_per_grid"]

        current_price = ticker.get("trade_price", 0)

        if current_price <= 0 or current_price < lower or current_price > upper:
            return Signal(action="hold", market=self.market, reason="가격이 그리드 범위 밖입니다")

        grid_step = (upper - lower) / grid_count
        grid_levels = [lower + i * grid_step for i in range(grid_count + 1)]

        # Find which grid level we're at
        for i, level in enumerate(grid_levels[:-1]):
            next_level = grid_levels[i + 1]
            if level <= current_price < next_level:
                distance_to_lower = current_price - level
                distance_to_upper = next_level - current_price

                if distance_to_lower < grid_step * 0.15:
                    # Near lower grid line → buy
                    volume = amount_per_grid / current_price
                    return Signal(
                        action="buy",
                        market=self.market,
                        price=current_price,
                        volume=volume,
                        confidence=0.8,
                        reason=f"그리드 하단 도달 (레벨 {i}): {level:,.0f}원",
                    )
                elif distance_to_upper < grid_step * 0.15:
                    # Near upper grid line → sell
                    volume = amount_per_grid / current_price
                    return Signal(
                        action="sell",
                        market=self.market,
                        price=current_price,
                        volume=volume,
                        confidence=0.8,
                        reason=f"그리드 상단 도달 (레벨 {i+1}): {next_level:,.0f}원",
                    )
                break

        return Signal(action="hold", market=self.market, reason="그리드 레벨 사이 대기 중")
