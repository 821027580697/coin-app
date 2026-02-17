"""Order and trade history routes."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.database import get_db
from app.models.user import User
from app.models.order import Order
from app.models.trade import Trade
from app.schemas.order import OrderResponse, TradeResponse
from app.security import get_current_user

router = APIRouter(prefix="/orders", tags=["주문"])


@router.get("/", response_model=list[OrderResponse])
async def list_orders(
    market: str = Query(None),
    status: str = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(Order).where(Order.user_id == user.id)
    if market:
        query = query.where(Order.market == market)
    if status:
        query = query.where(Order.status == status)
    query = query.order_by(desc(Order.created_at)).offset(offset).limit(limit)

    result = await db.execute(query)
    return result.scalars().all()


@router.get("/trades", response_model=list[TradeResponse])
async def list_trades(
    market: str = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(Trade).where(Trade.user_id == user.id)
    if market:
        query = query.where(Trade.market == market)
    query = query.order_by(desc(Trade.executed_at)).offset(offset).limit(limit)

    result = await db.execute(query)
    return result.scalars().all()
