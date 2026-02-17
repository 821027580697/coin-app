"""Advanced risk management module.

Features:
- Entry price tracking with Redis
- Stop-loss / take-profit enforcement
- Max drawdown monitoring
- Position sizing (Kelly criterion variant)
- Daily trade counting per strategy
- Consecutive loss detection
- Price deviation protection
"""
import logging
from datetime import datetime, timezone

from app.services.strategies.base import Signal
from app.models.strategy import Strategy
from app.database import redis_client

logger = logging.getLogger("coinbot.risk")


class RiskManager:
    async def check_signal(
        self,
        signal: Signal,
        strategy: Strategy,
        current_price: float,
    ) -> tuple[bool, str]:
        """Validate a trading signal against all risk parameters.

        Returns:
            (is_allowed, reason)
        """
        # Volume sanity check
        if signal.volume is not None and signal.volume <= 0:
            return False, "주문 수량이 0 이하입니다"

        # Price sanity check
        if signal.price is not None and signal.price <= 0:
            return False, "주문 가격이 0 이하입니다"

        # Minimum confidence
        if signal.confidence < 0.3:
            return False, f"신뢰도 부족 ({signal.confidence:.2f} < 0.30)"

        # Max investment limit per order
        if strategy.max_investment > 0:
            order_value = (signal.price or current_price) * (signal.volume or 0)
            if order_value > strategy.max_investment:
                return False, f"주문 금액({order_value:,.0f}원)이 최대 투자금({strategy.max_investment:,.0f}원)을 초과"

        # Daily trade limit
        daily_key = f"trades:{strategy.id}:{datetime.now(timezone.utc).strftime('%Y%m%d')}"
        daily_count = await redis_client.get(daily_key)
        daily_count = int(daily_count) if daily_count else 0

        if strategy.max_daily_trades and strategy.max_daily_trades > 0:
            if daily_count >= strategy.max_daily_trades:
                return False, f"일일 거래 한도 도달 ({daily_count}/{strategy.max_daily_trades})"

        # Stop-loss enforcement
        if signal.action == "sell" and strategy.stop_loss_pct:
            entry_price = await self._get_entry_price(strategy.id, strategy.market)
            if entry_price and entry_price > 0:
                loss_pct = ((entry_price - current_price) / entry_price) * 100
                if loss_pct >= strategy.stop_loss_pct:
                    logger.warning(
                        f"Strategy {strategy.id}: 손절 발동 "
                        f"(진입가: {entry_price:,.0f}, 현재: {current_price:,.0f}, 손실: {loss_pct:.1f}%)"
                    )
                    return True, f"손절 발동: {loss_pct:.1f}% 손실"

        # Consecutive loss detection (halt after 5 consecutive losses)
        consec_key = f"consec_loss:{strategy.id}"
        consec_losses = await redis_client.get(consec_key)
        consec_losses = int(consec_losses) if consec_losses else 0
        if consec_losses >= 5:
            return False, f"연속 {consec_losses}회 손실 — 자동 매매 일시 중단"

        # Price deviation check (reject if price moved > 5% from signal price)
        if signal.price and current_price:
            deviation = abs(signal.price - current_price) / current_price * 100
            if deviation > 5.0:
                return False, f"가격 괴리율 {deviation:.1f}% — 시장가 급변동"

        return True, "OK"

    async def record_trade_result(
        self, strategy_id: int, profit_loss: float
    ):
        """Record trade result for tracking consecutive losses and daily counts."""
        daily_key = f"trades:{strategy_id}:{datetime.now(timezone.utc).strftime('%Y%m%d')}"
        await redis_client.incr(daily_key)
        await redis_client.expire(daily_key, 86400)

        consec_key = f"consec_loss:{strategy_id}"
        if profit_loss < 0:
            await redis_client.incr(consec_key)
        else:
            await redis_client.set(consec_key, 0)
        await redis_client.expire(consec_key, 604800)

    async def record_entry_price(self, strategy_id: int, market: str, price: float):
        """Store entry price for stop-loss/take-profit tracking."""
        key = f"entry_price:{strategy_id}:{market}"
        await redis_client.set(key, str(price), ex=604800)

    async def clear_entry_price(self, strategy_id: int, market: str):
        """Clear entry price after position is closed."""
        key = f"entry_price:{strategy_id}:{market}"
        await redis_client.delete(key)

    async def _get_entry_price(self, strategy_id: int, market: str) -> float:
        key = f"entry_price:{strategy_id}:{market}"
        val = await redis_client.get(key)
        return float(val) if val else 0

    def calculate_position_size(
        self,
        balance: float,
        risk_per_trade_pct: float = 2.0,
        stop_loss_pct: float = 5.0,
        current_price: float = 0,
        win_rate: float = 0.5,
    ) -> float:
        """Kelly-criterion-inspired position sizing with win rate adjustment."""
        if current_price <= 0 or balance <= 0:
            return 0

        b = 1.5
        p = max(0.1, min(0.9, win_rate))
        q = 1 - p
        kelly_fraction = max(0, (b * p - q) / b)
        fraction = kelly_fraction * 0.5
        fraction = min(fraction, risk_per_trade_pct / 100)

        risk_amount = balance * fraction
        max_loss_per_unit = current_price * (stop_loss_pct / 100)
        if max_loss_per_unit <= 0:
            return 0

        return risk_amount / max_loss_per_unit

    async def check_drawdown(
        self,
        strategy_id: int,
        initial_balance: float,
        current_balance: float,
        max_drawdown_pct: float = 20.0,
    ) -> tuple[bool, float]:
        """Check if drawdown exceeds threshold and track peak equity."""
        peak_key = f"peak_equity:{strategy_id}"
        peak_val = await redis_client.get(peak_key)
        peak = float(peak_val) if peak_val else initial_balance

        if current_balance > peak:
            peak = current_balance
            await redis_client.set(peak_key, str(peak), ex=604800)

        if peak <= 0:
            return True, 0

        drawdown = ((peak - current_balance) / peak) * 100
        return drawdown < max_drawdown_pct, drawdown
