from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class AlertCreate(BaseModel):
    alert_type: str
    channel: str = "web"
    title: str
    message: str
    market: Optional[str] = None
    target_price: Optional[float] = None


class AlertResponse(BaseModel):
    id: int
    alert_type: str
    channel: str
    title: str
    message: str
    market: Optional[str]
    target_price: Optional[float]
    is_read: bool
    is_sent: bool
    is_active: bool
    created_at: datetime
    triggered_at: Optional[datetime]

    class Config:
        from_attributes = True


class AlertUpdate(BaseModel):
    is_read: Optional[bool] = None
    is_active: Optional[bool] = None
