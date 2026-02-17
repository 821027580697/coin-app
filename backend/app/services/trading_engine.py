"""Core trading engine — orchestrates strategy execution with full lifecycle management.

v2 enhancements:
- Entry price tracking for stop-loss/take-profit
- WebSocket event push on trade execution
- Notification dispatch on trades and errors
- Daily trade count enforcement via Redis
- Proper P&L calculation for sell trades
"""
import json
import logging
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.strategy import Strategy, StrategyStatus
from app.models.order import Order, OrderSide, OrderType, OrderStatus
from app.models.trade import Trade, TradeSide
from app.models.api_key import ApiKey
from app.models.user import User
from app.services.upbit import UpbitClient, get_candles, get_ticker
from app.services.strategies import STRATEGY_MAP
from app.services.risk_manager import RiskManager
from app.services.notification import NotificationService

logger = logging.getLogger("coinbot.engine")


class TradingEngine:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.risk_manager = RiskManager()
        self.notification = NotificationService()

    async def execute_strategy(self, strategy: Strategy):
        """Execute a single strategy cycle with full lifecycle management."""
        if strategy.status != StrategyStatus.RUNNING:
            return

        try:
            # Get API key
            result = await self.db.execute(
                select(ApiKey).where(
                    ApiKey.id == strategy.api_key_id,
                    ApiKey.is_active == True,
                )
            )
            api_key = result.scalar_one_or_none()
            if not api_key:
                logger.error(f"Strategy {strategy.id}: no active API key")
                return

            # Get market data
            try:
                candles = await get_candles(strategy.market, "minutes/1", 200)
                tickers = await get_ticker(strategy.market)
            except Exception as e:
                logger.error(f"Strategy {strategy.id}: market data fetch failed: {e}")
                return

            if not tickers:
                return
            ticker = tickers[0]
            current_price = ticker.get("trade_price", 0)

            # Run strategy analysis
            params = json.loads(strategy.parameters)
            strategy_cls = STRATEGY_MAP.get(strategy.strategy_type.value)
            if not strategy_cls:
                logger.error(f"Unknown strategy type: {strategy.strategy_type}")
                return

            engine = strategy_cls(params, strategy.market)
            if not engine.validate_params():
                logger.error(f"Strategy {strategy.id}: invalid parameters")
                strategy.status = StrategyStatus.ERROR
                self.db.add(strategy)
                await self.db.flush()
                return

            signal = await engine.analyze(candles, ticker)

            if signal.action == "hold":
                logger.debug(f"Strategy {strategy.id}: HOLD - {signal.reason}")
                return

            # Drawdown check
            dd_ok, dd_pct = await self.risk_manager.check_drawdown(
                strategy_id=strategy.id,
                initial_balance=strategy.max_investment,
                current_balance=strategy.max_investment + strategy.total_profit,
            )
            if not dd_ok:
                logger.warning(f"Strategy {strategy.id}: 낙폭 한도 초과 ({dd_pct:.1f}%), 자동 중지")
                strategy.status = StrategyStatus.STOPPED
                strategy.stopped_at = datetime.now(timezone.utc)
                self.db.add(strategy)
                await self.db.flush()
                await self._notify_user(strategy, f"전략 '{strategy.name}' 최대 낙폭 초과로 자동 중지됨 ({dd_pct:.1f}%)")
                return

            # Risk check
            risk_ok, risk_reason = await self.risk_manager.check_signal(
                signal=signal,
                strategy=strategy,
                current_price=current_price,
            )
            if not risk_ok:
                logger.warning(f"Strategy {strategy.id}: RISK BLOCKED - {risk_reason}")
                return

            # Place order
            client = UpbitClient(api_key.encrypted_access_key, api_key.encrypted_secret_key)
            side = "bid" if signal.action == "buy" else "ask"

            upbit_order = await client.place_order(
                market=strategy.market,
                side=side,
                volume=signal.volume,
                price=signal.price,
                ord_type="limit",
            )

            # Record order
            order = Order(
                user_id=strategy.user_id,
                strategy_id=strategy.id,
                upbit_order_id=upbit_order.get("uuid"),
                market=strategy.market,
                side=OrderSide.BUY if signal.action == "buy" else OrderSide.SELL,
                order_type=OrderType.LIMIT,
                price=signal.price,
                volume=signal.volume,
                status=OrderStatus.PLACED,
            )
            self.db.add(order)

            # Calculate P&L for sell trades
            profit_loss = None
            profit_loss_pct = None
            if signal.action == "sell":
                entry_price = await self.risk_manager._get_entry_price(strategy.id, strategy.market)
                if entry_price > 0:
                    profit_loss = (signal.price - entry_price) * signal.volume
                    profit_loss_pct = ((signal.price - entry_price) / entry_price) * 100
                    strategy.total_profit += profit_loss
                    await self.risk_manager.record_trade_result(strategy.id, profit_loss)
                    await self.risk_manager.clear_entry_price(strategy.id, strategy.market)

            # Track entry price for buy trades
            if signal.action == "buy":
                await self.risk_manager.record_entry_price(strategy.id, strategy.market, signal.price)

            # Record trade
            trade = Trade(
                user_id=strategy.user_id,
                strategy_id=strategy.id,
                market=strategy.market,
                side=TradeSide.BUY if signal.action == "buy" else TradeSide.SELL,
                price=signal.price,
                volume=signal.volume,
                total_krw=signal.price * signal.volume,
                profit_loss=profit_loss,
                profit_loss_pct=profit_loss_pct,
                executed_at=datetime.now(timezone.utc),
            )
            self.db.add(trade)

            # Update strategy stats
            strategy.total_trades += 1
            if profit_loss is not None and profit_loss > 0:
                wins = (strategy.win_rate / 100) * (strategy.total_trades - 1)
                strategy.win_rate = ((wins + 1) / strategy.total_trades) * 100
            self.db.add(strategy)

            await self.db.flush()

            log_msg = (
                f"Strategy {strategy.id}: {signal.action.upper()} "
                f"{signal.volume:.8f} @ {signal.price:,.0f} - {signal.reason}"
            )
            if profit_loss is not None:
                log_msg += f" (P&L: {profit_loss:,.0f}원)"
            logger.info(log_msg)

            # Push WebSocket notification
            try:
                from app.routes.websocket import push_user_event
                await push_user_event(strategy.user_id, "trade_executed", {
                    "strategy_id": strategy.id,
                    "strategy_name": strategy.name,
                    "action": signal.action,
                    "market": strategy.market,
                    "price": signal.price,
                    "volume": signal.volume,
                    "profit_loss": profit_loss,
                    "reason": signal.reason,
                })
            except Exception:
                pass

            # Send notification
            await self._notify_user(
                strategy,
                self.notification.format_trade_alert(
                    signal.action, strategy.market, signal.price,
                    signal.volume, strategy.name, signal.reason,
                ),
            )

        except Exception as e:
            logger.error(f"Strategy {strategy.id} execution error: {e}", exc_info=True)
            strategy.status = StrategyStatus.ERROR
            self.db.add(strategy)
            await self.db.flush()
            await self._notify_user(strategy, f"전략 '{strategy.name}' 오류 발생: {e}")

    async def _notify_user(self, strategy: Strategy, message: str):
        """Load user and dispatch notification."""
        try:
            result = await self.db.execute(
                select(User).where(User.id == strategy.user_id)
            )
            user = result.scalar_one_or_none()
            if user:
                await self.notification.notify_user(
                    channel="all",
                    message=message,
                    telegram_chat_id=user.telegram_chat_id,
                    kakao_token=user.kakao_access_token,
                )
        except Exception as e:
            logger.error(f"Notification failed: {e}")

    async def run_all_active(self):
        """Execute all active strategies sequentially."""
        result = await self.db.execute(
            select(Strategy).where(Strategy.status == StrategyStatus.RUNNING)
        )
        strategies = result.scalars().all()
        logger.info(f"Executing {len(strategies)} active strategies")
        for strategy in strategies:
            await self.execute_strategy(strategy)
