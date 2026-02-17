from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime


class UserRegister(BaseModel):
    email: EmailStr
    username: str
    password: str


class UserLogin(BaseModel):
    email: str
    password: str
    totp_code: Optional[str] = None


class UserResponse(BaseModel):
    id: int
    email: str
    username: str
    is_active: bool
    is_2fa_enabled: bool
    telegram_chat_id: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenRefresh(BaseModel):
    refresh_token: str


class Enable2FA(BaseModel):
    totp_code: str


class Setup2FAResponse(BaseModel):
    secret: str
    qr_code_url: str


class ApiKeyCreate(BaseModel):
    exchange: str = "upbit"
    label: Optional[str] = None
    access_key: str
    secret_key: str


class ApiKeyResponse(BaseModel):
    id: int
    exchange: str
    label: Optional[str]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class UpdateProfile(BaseModel):
    username: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    allowed_ips: Optional[str] = None
