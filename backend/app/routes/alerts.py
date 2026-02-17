"""Alert management routes."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.database import get_db
from app.models.user import User
from app.models.alert import Alert
from app.schemas.alert import AlertCreate, AlertResponse, AlertUpdate
from app.security import get_current_user

router = APIRouter(prefix="/alerts", tags=["알림"])


@router.post("/", response_model=AlertResponse, status_code=201)
async def create_alert(
    data: AlertCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    alert = Alert(
        user_id=user.id,
        alert_type=data.alert_type,
        channel=data.channel,
        title=data.title,
        message=data.message,
        market=data.market,
        target_price=data.target_price,
    )
    db.add(alert)
    await db.flush()
    await db.refresh(alert)
    return alert


@router.get("/", response_model=list[AlertResponse])
async def list_alerts(
    is_read: bool = Query(None),
    limit: int = Query(50, le=200),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(Alert).where(Alert.user_id == user.id)
    if is_read is not None:
        query = query.where(Alert.is_read == is_read)
    query = query.order_by(desc(Alert.created_at)).limit(limit)

    result = await db.execute(query)
    return result.scalars().all()


@router.put("/{alert_id}", response_model=AlertResponse)
async def update_alert(
    alert_id: int,
    data: AlertUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Alert).where(Alert.id == alert_id, Alert.user_id == user.id)
    )
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="알림을 찾을 수 없습니다")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(alert, field, value)

    db.add(alert)
    await db.flush()
    await db.refresh(alert)
    return alert


@router.post("/read-all")
async def mark_all_read(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Alert).where(Alert.user_id == user.id, Alert.is_read == False)
    )
    alerts = result.scalars().all()
    for alert in alerts:
        alert.is_read = True
        db.add(alert)
    await db.flush()
    return {"message": f"{len(alerts)}개의 알림을 읽음 처리했습니다"}


@router.delete("/{alert_id}")
async def delete_alert(
    alert_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Alert).where(Alert.id == alert_id, Alert.user_id == user.id)
    )
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="알림을 찾을 수 없습니다")

    await db.delete(alert)
    await db.flush()
    return {"message": "알림이 삭제되었습니다"}
