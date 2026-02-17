"""Core trading engine - orchestrates strategy execution and order placement."""
import json
import logging
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.strategy import Strategy, StrategyStatus
from app.models.order import Order, OrderSide, OrderType, OrderStatus
from app.models.trade import Trade, TradeSide
from app.models.api_key import ApiKey
from app.services.upbit import UpbitClient, get_candles, get_ticker
from app.services.strategies import STRATEGY_MAP
from app.services.risk_manager import RiskManager

logger = logging.getLogger(__name__)


class TradingEngine:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.risk_manager = RiskManager()

    async def execute_strategy(self, strategy: Strategy):
        """Execute a single strategy cycle."""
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
            candles = await get_candles(strategy.market, "minutes/1", 200)
            tickers = await get_ticker(strategy.market)
            if not tickers:
                return
            ticker = tickers[0]

            # Run strategy analysis
            params = json.loads(strategy.parameters)
            strategy_cls = STRATEGY_MAP.get(strategy.strategy_type.value)
            if not strategy_cls:
                logger.error(f"Unknown strategy type: {strategy.strategy_type}")
                return

            engine = strategy_cls(params, strategy.market)
            signal = await engine.analyze(candles, ticker)

            if signal.action == "hold":
                logger.info(f"Strategy {strategy.id}: HOLD - {signal.reason}")
                return

            # Risk check
            risk_ok, risk_reason = self.risk_manager.check_signal(
                signal=signal,
                strategy=strategy,
                current_price=ticker.get("trade_price", 0),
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

            # Record order in DB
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

            # Record trade
            trade = Trade(
                user_id=strategy.user_id,
                strategy_id=strategy.id,
                market=strategy.market,
                side=TradeSide.BUY if signal.action == "buy" else TradeSide.SELL,
                price=signal.price,
                volume=signal.volume,
                total_krw=signal.price * signal.volume,
                executed_at=datetime.now(timezone.utc),
            )
            self.db.add(trade)

            # Update strategy stats
            strategy.total_trades += 1
            self.db.add(strategy)

            await self.db.flush()
            logger.info(
                f"Strategy {strategy.id}: {signal.action.upper()} "
                f"{signal.volume:.8f} @ {signal.price:,.0f} - {signal.reason}"
            )

        except Exception as e:
            logger.error(f"Strategy {strategy.id} execution error: {e}")
            strategy.status = StrategyStatus.ERROR
            self.db.add(strategy)
            await self.db.flush()

    async def run_all_active(self):
        """Execute all active strategies."""
        result = await self.db.execute(
            select(Strategy).where(Strategy.status == StrategyStatus.RUNNING)
        )
        strategies = result.scalars().all()
        for strategy in strategies:
            await self.execute_strategy(strategy)
