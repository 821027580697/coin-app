"""Background task scheduler using APScheduler.

Manages periodic execution of:
- Trading strategy cycles (every 60s)
- Portfolio snapshot captures (every hour)
- Alert condition monitoring (every 30s)
- Stale order cleanup (every 5 min)
"""
import logging
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy import select, and_

from app.database import async_session, redis_client
from app.models.strategy import Strategy, StrategyStatus
from app.models.alert import Alert, AlertType
from app.models.order import Order, OrderStatus
from app.models.portfolio import PortfolioSnapshot
from app.services.trading_engine import TradingEngine
from app.services.notification import NotificationService
from app.services.upbit import get_ticker

logger = logging.getLogger("coinbot.scheduler")

scheduler = AsyncIOScheduler(timezone="Asia/Seoul")
notification_service = NotificationService()


async def execute_strategies():
    """Run all active strategies once."""
    logger.debug("Scheduler: executing active strategies...")
    async with async_session() as db:
        try:
            engine = TradingEngine(db)
            await engine.run_all_active()
            await db.commit()
        except Exception as e:
            logger.error(f"Strategy execution cycle error: {e}")
            await db.rollback()


async def capture_portfolio_snapshots():
    """Take hourly portfolio snapshots for all users with active strategies."""
    logger.info("Scheduler: capturing portfolio snapshots...")
    async with async_session() as db:
        try:
            result = await db.execute(
                select(Strategy.user_id)
                .where(Strategy.status == StrategyStatus.RUNNING)
                .distinct()
            )
            active_user_ids = [row[0] for row in result.fetchall()]

            for user_id in active_user_ids:
                # Get latest portfolio data from Redis or compute
                cached_value = await redis_client.get(f"portfolio:{user_id}:total")
                total_value = float(cached_value) if cached_value else 0

                snapshot = PortfolioSnapshot(
                    user_id=user_id,
                    total_krw=0,
                    total_btc_value=0,
                    total_asset_value=total_value,
                    holdings="{}",
                    snapshot_at=datetime.now(timezone.utc),
                )
                db.add(snapshot)

            await db.commit()
            logger.info(f"Captured snapshots for {len(active_user_ids)} users")
        except Exception as e:
            logger.error(f"Portfolio snapshot error: {e}")
            await db.rollback()


async def check_price_alerts():
    """Monitor price alert conditions and trigger notifications."""
    logger.debug("Scheduler: checking price alerts...")
    async with async_session() as db:
        try:
            result = await db.execute(
                select(Alert).where(
                    and_(
                        Alert.is_active == True,
                        Alert.is_sent == False,
                        Alert.alert_type.in_([AlertType.PRICE_ABOVE, AlertType.PRICE_BELOW]),
                        Alert.market.isnot(None),
                        Alert.target_price.isnot(None),
                    )
                )
            )
            alerts = result.scalars().all()
            if not alerts:
                return

            # Group alerts by market
            market_alerts: dict[str, list] = {}
            for alert in alerts:
                market_alerts.setdefault(alert.market, []).append(alert)

            # Fetch tickers for all relevant markets
            markets_str = ",".join(market_alerts.keys())
            try:
                tickers = await get_ticker(markets_str)
            except Exception:
                return

            ticker_map = {t["market"]: t for t in tickers}

            for market, alert_list in market_alerts.items():
                ticker = ticker_map.get(market)
                if not ticker:
                    continue
                current_price = ticker.get("trade_price", 0)

                for alert in alert_list:
                    triggered = False
                    if alert.alert_type == AlertType.PRICE_ABOVE and current_price >= alert.target_price:
                        triggered = True
                    elif alert.alert_type == AlertType.PRICE_BELOW and current_price <= alert.target_price:
                        triggered = True

                    if triggered:
                        alert.is_sent = True
                        alert.triggered_at = datetime.now(timezone.utc)
                        db.add(alert)

                        # Load user for notification channels
                        from app.models.user import User
                        user_result = await db.execute(
                            select(User).where(User.id == alert.user_id)
                        )
                        user = user_result.scalar_one_or_none()
                        if user:
                            msg = (
                                f"[가격 알림] {market}\n"
                                f"현재가: {current_price:,.0f}원\n"
                                f"목표가: {alert.target_price:,.0f}원\n"
                                f"{'상승 도달' if alert.alert_type == AlertType.PRICE_ABOVE else '하락 도달'}"
                            )
                            await notification_service.notify_user(
                                channel=alert.channel.value,
                                message=msg,
                                telegram_chat_id=user.telegram_chat_id,
                                kakao_token=user.kakao_access_token,
                            )

            await db.commit()
        except Exception as e:
            logger.error(f"Alert check error: {e}")
            await db.rollback()


async def cleanup_stale_orders():
    """Cancel orders stuck in PENDING/PLACED state for too long."""
    logger.debug("Scheduler: cleaning up stale orders...")
    async with async_session() as db:
        try:
            cutoff = datetime.now(timezone.utc)
            result = await db.execute(
                select(Order).where(
                    Order.status.in_([OrderStatus.PENDING, OrderStatus.PLACED]),
                )
            )
            orders = result.scalars().all()
            stale_count = 0
            for order in orders:
                if order.created_at and (cutoff - order.created_at).total_seconds() > 3600:
                    order.status = OrderStatus.CANCELLED
                    db.add(order)
                    stale_count += 1

            if stale_count > 0:
                await db.commit()
                logger.info(f"Cancelled {stale_count} stale orders")
        except Exception as e:
            logger.error(f"Order cleanup error: {e}")
            await db.rollback()


def start_scheduler():
    """Initialize and start the scheduler with all jobs."""
    scheduler.add_job(
        execute_strategies,
        IntervalTrigger(seconds=60),
        id="execute_strategies",
        name="전략 실행 (60초)",
        replace_existing=True,
        max_instances=1,
    )
    scheduler.add_job(
        capture_portfolio_snapshots,
        IntervalTrigger(hours=1),
        id="capture_snapshots",
        name="포트폴리오 스냅샷 (1시간)",
        replace_existing=True,
        max_instances=1,
    )
    scheduler.add_job(
        check_price_alerts,
        IntervalTrigger(seconds=30),
        id="check_alerts",
        name="가격 알림 확인 (30초)",
        replace_existing=True,
        max_instances=1,
    )
    scheduler.add_job(
        cleanup_stale_orders,
        IntervalTrigger(minutes=5),
        id="cleanup_orders",
        name="미체결 주문 정리 (5분)",
        replace_existing=True,
        max_instances=1,
    )

    scheduler.start()
    logger.info("Scheduler started with 4 jobs")


def stop_scheduler():
    """Gracefully shut down the scheduler."""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")
