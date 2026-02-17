"""Strategy CRUD, control, and monitoring routes."""
import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.user import User
from app.models.api_key import ApiKey
from app.models.strategy import Strategy, StrategyType, StrategyStatus
from app.schemas.strategy import StrategyCreate, StrategyUpdate, StrategyResponse
from app.security import get_current_user
from app.services.strategies import STRATEGY_MAP
from app.services.trading_engine import TradingEngine

logger = logging.getLogger("coinbot.strategies")

router = APIRouter(prefix="/strategies", tags=["전략"])


def _validate_strategy_params(strategy_type: str, parameters: str) -> tuple[bool, str]:
    """Validate strategy parameters before creation or start."""
    cls = STRATEGY_MAP.get(strategy_type)
    if not cls:
        return False, f"지원하지 않는 전략 유형입니다: {strategy_type}"

    try:
        params = json.loads(parameters)
    except json.JSONDecodeError:
        return False, "파라미터가 올바른 JSON 형식이 아닙니다"

    instance = cls(params, "KRW-BTC")
    if not instance.validate_params():
        return False, f"{strategy_type} 전략에 필요한 파라미터가 누락되었습니다"

    return True, "OK"


@router.post("/", response_model=StrategyResponse, status_code=201)
async def create_strategy(
    data: StrategyCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Validate strategy type
    try:
        strategy_type = StrategyType(data.strategy_type)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"지원하지 않는 전략 유형: {data.strategy_type}")

    # Validate parameters
    valid, reason = _validate_strategy_params(data.strategy_type, data.parameters)
    if not valid:
        raise HTTPException(status_code=400, detail=reason)

    # Validate market format
    if not data.market or "-" not in data.market:
        raise HTTPException(status_code=400, detail="올바른 마켓 형식이 아닙니다 (예: KRW-BTC)")

    # Validate API key belongs to user
    if data.api_key_id:
        key_result = await db.execute(
            select(ApiKey).where(ApiKey.id == data.api_key_id, ApiKey.user_id == user.id)
        )
        if not key_result.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="유효하지 않은 API 키입니다")

    strategy = Strategy(
        user_id=user.id,
        name=data.name,
        strategy_type=strategy_type,
        market=data.market.upper(),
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
    logger.info(f"Strategy created: {strategy.id} ({strategy.strategy_type.value}) by user {user.id}")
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

    # Validate new parameters if provided
    if data.parameters is not None:
        valid, reason = _validate_strategy_params(strategy.strategy_type.value, data.parameters)
        if not valid:
            raise HTTPException(status_code=400, detail=reason)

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

    # Pre-flight checks
    valid, reason = _validate_strategy_params(strategy.strategy_type.value, strategy.parameters)
    if not valid:
        raise HTTPException(status_code=400, detail=f"전략 파라미터 오류: {reason}")

    if not strategy.api_key_id:
        raise HTTPException(status_code=400, detail="API 키가 연결되지 않았습니다")

    key_result = await db.execute(
        select(ApiKey).where(ApiKey.id == strategy.api_key_id, ApiKey.is_active == True)
    )
    if not key_result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="연결된 API 키가 비활성 상태입니다")

    strategy.status = StrategyStatus.RUNNING
    strategy.started_at = datetime.now(timezone.utc)
    db.add(strategy)
    await db.flush()
    await db.refresh(strategy)

    # Trigger immediate first execution
    try:
        engine = TradingEngine(db)
        await engine.execute_strategy(strategy)
        await db.commit()
    except Exception as e:
        logger.error(f"Initial strategy execution failed: {e}")

    # Push WebSocket notification
    from app.routes.websocket import push_user_event
    await push_user_event(user.id, "strategy_started", {
        "strategy_id": strategy.id,
        "name": strategy.name,
        "market": strategy.market,
    })

    logger.info(f"Strategy {strategy.id} started by user {user.id}")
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

    from app.routes.websocket import push_user_event
    await push_user_event(user.id, "strategy_stopped", {
        "strategy_id": strategy.id,
        "name": strategy.name,
    })

    logger.info(f"Strategy {strategy.id} stopped by user {user.id}")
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
