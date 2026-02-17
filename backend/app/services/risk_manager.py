"""Risk management module.

Checks trading signals against configurable risk limits
before allowing order execution.
"""
import logging
from app.services.strategies.base import Signal
from app.models.strategy import Strategy

logger = logging.getLogger(__name__)


class RiskManager:
    def check_signal(
        self,
        signal: Signal,
        strategy: Strategy,
        current_price: float,
    ) -> tuple[bool, str]:
        """Validate a trading signal against risk parameters.

        Returns:
            (is_allowed, reason)
        """
        # Max investment limit
        if strategy.max_investment > 0:
            order_value = (signal.price or current_price) * (signal.volume or 0)
            if order_value > strategy.max_investment:
                return False, f"주문 금액({order_value:,.0f}원)이 최대 투자금({strategy.max_investment:,.0f}원)을 초과"

        # Daily trade limit
        if strategy.max_daily_trades and strategy.max_daily_trades > 0:
            if strategy.total_trades >= strategy.max_daily_trades:
                return False, f"일일 거래 한도 도달 ({strategy.max_daily_trades}회)"

        # Minimum confidence
        if signal.confidence < 0.3:
            return False, f"신뢰도 부족 ({signal.confidence:.2f} < 0.30)"

        # Stop loss check (for sells)
        if signal.action == "sell" and strategy.stop_loss_pct:
            # Simplified: would need entry price tracking in production
            pass

        # Volume sanity check
        if signal.volume and signal.volume <= 0:
            return False, "주문 수량이 0 이하입니다"

        # Price sanity check
        if signal.price and signal.price <= 0:
            return False, "주문 가격이 0 이하입니다"

        return True, "OK"

    def calculate_position_size(
        self,
        balance: float,
        risk_per_trade_pct: float = 2.0,
        stop_loss_pct: float = 5.0,
        current_price: float = 0,
    ) -> float:
        """Kelly-criterion-inspired position sizing.

        Args:
            balance: Available KRW balance
            risk_per_trade_pct: Max % of balance to risk per trade
            stop_loss_pct: Expected stop loss %
            current_price: Current market price

        Returns:
            Recommended volume in crypto units
        """
        if current_price <= 0 or balance <= 0:
            return 0

        risk_amount = balance * (risk_per_trade_pct / 100)
        max_loss_per_unit = current_price * (stop_loss_pct / 100)

        if max_loss_per_unit <= 0:
            return 0

        volume = risk_amount / max_loss_per_unit
        return volume

    def check_drawdown(
        self,
        initial_balance: float,
        current_balance: float,
        max_drawdown_pct: float = 20.0,
    ) -> tuple[bool, float]:
        """Check if drawdown exceeds threshold.

        Returns:
            (is_within_limit, current_drawdown_pct)
        """
        if initial_balance <= 0:
            return True, 0

        drawdown = ((initial_balance - current_balance) / initial_balance) * 100
        return drawdown < max_drawdown_pct, drawdown
