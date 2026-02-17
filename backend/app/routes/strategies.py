"""Strategy CRUD and control routes."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.user import User
from app.models.strategy import Strategy, StrategyType, StrategyStatus
from app.schemas.strategy import StrategyCreate, StrategyUpdate, StrategyResponse
from app.security import get_current_user

router = APIRouter(prefix="/strategies", tags=["전략"])


@router.post("/", response_model=StrategyResponse, status_code=201)
async def create_strategy(
    data: StrategyCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    strategy = Strategy(
        user_id=user.id,
        name=data.name,
        strategy_type=StrategyType(data.strategy_type),
        market=data.market,
        api_key_id=data.api_key_id,
        parameters=data.parameters,
        max_investment=data.max_investment,
        stop_loss_pct=data.stop_loss_pct,
        take_profit_pct=data.take_profit_pct,
        max_daily_trades=data.max_daily_trades,
    )
    db.add(strategy)
    await db.flush()
    await db.refresh(strategy)
    return strategy


@router.get("/", response_model=list[StrategyResponse])
async def list_strategies(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Strategy)
        .where(Strategy.user_id == user.id)
        .order_by(Strategy.created_at.desc())
    )
    return result.scalars().all()


@router.get("/{strategy_id}", response_model=StrategyResponse)
async def get_strategy(
    strategy_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Strategy).where(Strategy.id == strategy_id, Strategy.user_id == user.id)
    )
    strategy = result.scalar_one_or_none()
    if not strategy:
        raise HTTPException(status_code=404, detail="전략을 찾을 수 없습니다")
    return strategy


@router.put("/{strategy_id}", response_model=StrategyResponse)
async def update_strategy(
    strategy_id: int,
    data: StrategyUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Strategy).where(Strategy.id == strategy_id, Strategy.user_id == user.id)
    )
    strategy = result.scalar_one_or_none()
    if not strategy:
        raise HTTPException(status_code=404, detail="전략을 찾을 수 없습니다")

    if strategy.status == StrategyStatus.RUNNING:
        raise HTTPException(status_code=400, detail="실행 중인 전략은 수정할 수 없습니다")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(strategy, field, value)

    db.add(strategy)
    await db.flush()
    await db.refresh(strategy)
    return strategy


@router.post("/{strategy_id}/start", response_model=StrategyResponse)
async def start_strategy(
    strategy_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Strategy).where(Strategy.id == strategy_id, Strategy.user_id == user.id)
    )
    strategy = result.scalar_one_or_none()
    if not strategy:
        raise HTTPException(status_code=404, detail="전략을 찾을 수 없습니다")

    if strategy.status == StrategyStatus.RUNNING:
        raise HTTPException(status_code=400, detail="이미 실행 중입니다")

    strategy.status = StrategyStatus.RUNNING
    strategy.started_at = datetime.now(timezone.utc)
    db.add(strategy)
    await db.flush()
    await db.refresh(strategy)

    # TODO: Trigger trading engine to start executing this strategy
    return strategy


@router.post("/{strategy_id}/stop", response_model=StrategyResponse)
async def stop_strategy(
    strategy_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Strategy).where(Strategy.id == strategy_id, Strategy.user_id == user.id)
    )
    strategy = result.scalar_one_or_none()
    if not strategy:
        raise HTTPException(status_code=404, detail="전략을 찾을 수 없습니다")

    if strategy.status != StrategyStatus.RUNNING:
        raise HTTPException(status_code=400, detail="실행 중이 아닙니다")

    strategy.status = StrategyStatus.STOPPED
    strategy.stopped_at = datetime.now(timezone.utc)
    db.add(strategy)
    await db.flush()
    await db.refresh(strategy)

    return strategy


@router.delete("/{strategy_id}")
async def delete_strategy(
    strategy_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Strategy).where(Strategy.id == strategy_id, Strategy.user_id == user.id)
    )
    strategy = result.scalar_one_or_none()
    if not strategy:
        raise HTTPException(status_code=404, detail="전략을 찾을 수 없습니다")

    if strategy.status == StrategyStatus.RUNNING:
        raise HTTPException(status_code=400, detail="실행 중인 전략은 삭제할 수 없습니다. 먼저 중지하세요")

    await db.delete(strategy)
    await db.flush()
    return {"message": "전략이 삭제되었습니다"}
