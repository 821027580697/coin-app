"""Portfolio and balance routes."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.database import get_db
from app.models.user import User
from app.models.portfolio import PortfolioSnapshot
from app.security import get_current_user

router = APIRouter(prefix="/portfolio", tags=["포트폴리오"])


@router.get("/snapshots")
async def list_snapshots(
    limit: int = Query(30, le=365),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PortfolioSnapshot)
        .where(PortfolioSnapshot.user_id == user.id)
        .order_by(desc(PortfolioSnapshot.snapshot_at))
        .limit(limit)
    )
    snapshots = result.scalars().all()
    return [
        {
            "id": s.id,
            "total_krw": s.total_krw,
            "total_btc_value": s.total_btc_value,
            "total_asset_value": s.total_asset_value,
            "holdings": s.holdings,
            "daily_profit_loss": s.daily_profit_loss,
            "daily_profit_loss_pct": s.daily_profit_loss_pct,
            "cumulative_profit_loss": s.cumulative_profit_loss,
            "cumulative_profit_loss_pct": s.cumulative_profit_loss_pct,
            "snapshot_at": s.snapshot_at.isoformat(),
        }
        for s in snapshots
    ]


@router.get("/summary")
async def portfolio_summary(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PortfolioSnapshot)
        .where(PortfolioSnapshot.user_id == user.id)
        .order_by(desc(PortfolioSnapshot.snapshot_at))
        .limit(1)
    )
    latest = result.scalar_one_or_none()
    if not latest:
        return {
            "total_krw": 0,
            "total_asset_value": 0,
            "daily_profit_loss": 0,
            "daily_profit_loss_pct": 0,
            "cumulative_profit_loss": 0,
            "cumulative_profit_loss_pct": 0,
            "holdings": "{}",
        }

    return {
        "total_krw": latest.total_krw,
        "total_asset_value": latest.total_asset_value,
        "daily_profit_loss": latest.daily_profit_loss,
        "daily_profit_loss_pct": latest.daily_profit_loss_pct,
        "cumulative_profit_loss": latest.cumulative_profit_loss,
        "cumulative_profit_loss_pct": latest.cumulative_profit_loss_pct,
        "holdings": latest.holdings,
    }
