"""Authentication routes: register, login, 2FA, API key management."""
import io
import json

import pyotp
import qrcode
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.user import User
from app.models.api_key import ApiKey
from app.schemas.user import (
    UserRegister, UserLogin, UserResponse, TokenResponse,
    TokenRefresh, Enable2FA, Setup2FAResponse, ApiKeyCreate, ApiKeyResponse,
    UpdateProfile,
)
from app.security import (
    hash_password, verify_password, create_access_token,
    create_refresh_token, decode_token, get_current_user,
)
from app.utils.encryption import encrypt, decrypt

router = APIRouter(prefix="/auth", tags=["인증"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(data: UserRegister, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(
        select(User).where((User.email == data.email) | (User.username == data.username))
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="이미 사용 중인 이메일 또는 사용자명입니다")

    user = User(
        email=data.email,
        username=data.username,
        hashed_password=hash_password(data.password),
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
async def login(data: UserLogin, request: Request, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="이메일 또는 비밀번호가 올바르지 않습니다")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="비활성화된 계정입니다")

    # IP whitelist check
    if user.allowed_ips:
        allowed = json.loads(user.allowed_ips)
        client_ip = request.client.host
        if allowed and client_ip not in allowed:
            raise HTTPException(status_code=403, detail="허용되지 않은 IP입니다")

    # 2FA check
    if user.is_2fa_enabled:
        if not data.totp_code:
            raise HTTPException(status_code=400, detail="2FA 코드가 필요합니다")
        totp = pyotp.TOTP(user.totp_secret)
        if not totp.verify(data.totp_code):
            raise HTTPException(status_code=401, detail="잘못된 2FA 코드입니다")

    access_token = create_access_token({"sub": str(user.id)})
    refresh_token = create_refresh_token({"sub": str(user.id)})

    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(data: TokenRefresh, db: AsyncSession = Depends(get_db)):
    payload = decode_token(data.refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="잘못된 토큰 유형입니다")

    user_id = payload.get("sub")
    result = await db.execute(select(User).where(User.id == int(user_id)))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=401, detail="사용자를 찾을 수 없습니다")

    access_token = create_access_token({"sub": str(user.id)})
    new_refresh_token = create_refresh_token({"sub": str(user.id)})

    return TokenResponse(access_token=access_token, refresh_token=new_refresh_token)


@router.get("/me", response_model=UserResponse)
async def get_me(user: User = Depends(get_current_user)):
    return user


@router.put("/me", response_model=UserResponse)
async def update_me(
    data: UpdateProfile,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if data.username is not None:
        user.username = data.username
    if data.telegram_chat_id is not None:
        user.telegram_chat_id = data.telegram_chat_id
    if data.allowed_ips is not None:
        user.allowed_ips = data.allowed_ips
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


# ===== 2FA =====

@router.post("/2fa/setup", response_model=Setup2FAResponse)
async def setup_2fa(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    secret = pyotp.random_base32()
    user.totp_secret = secret
    db.add(user)
    await db.flush()

    totp = pyotp.TOTP(secret)
    provisioning_uri = totp.provisioning_uri(name=user.email, issuer_name="CoinBot")

    return Setup2FAResponse(secret=secret, qr_code_url=provisioning_uri)


@router.post("/2fa/enable")
async def enable_2fa(
    data: Enable2FA,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not user.totp_secret:
        raise HTTPException(status_code=400, detail="먼저 2FA 설정을 진행하세요")

    totp = pyotp.TOTP(user.totp_secret)
    if not totp.verify(data.totp_code):
        raise HTTPException(status_code=400, detail="잘못된 인증 코드입니다")

    user.is_2fa_enabled = True
    db.add(user)
    await db.flush()

    return {"message": "2FA가 활성화되었습니다"}


@router.post("/2fa/disable")
async def disable_2fa(
    data: Enable2FA,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not user.is_2fa_enabled:
        raise HTTPException(status_code=400, detail="2FA가 비활성화 상태입니다")

    totp = pyotp.TOTP(user.totp_secret)
    if not totp.verify(data.totp_code):
        raise HTTPException(status_code=400, detail="잘못된 인증 코드입니다")

    user.is_2fa_enabled = False
    user.totp_secret = None
    db.add(user)
    await db.flush()

    return {"message": "2FA가 비활성화되었습니다"}


# ===== API Keys =====

@router.post("/api-keys", response_model=ApiKeyResponse, status_code=201)
async def create_api_key(
    data: ApiKeyCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    api_key = ApiKey(
        user_id=user.id,
        exchange=data.exchange,
        label=data.label,
        encrypted_access_key=encrypt(data.access_key),
        encrypted_secret_key=encrypt(data.secret_key),
    )
    db.add(api_key)
    await db.flush()
    await db.refresh(api_key)
    return api_key


@router.get("/api-keys", response_model=list[ApiKeyResponse])
async def list_api_keys(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ApiKey).where(ApiKey.user_id == user.id).order_by(ApiKey.created_at.desc())
    )
    return result.scalars().all()


@router.delete("/api-keys/{key_id}")
async def delete_api_key(
    key_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ApiKey).where(ApiKey.id == key_id, ApiKey.user_id == user.id)
    )
    api_key = result.scalar_one_or_none()
    if not api_key:
        raise HTTPException(status_code=404, detail="API 키를 찾을 수 없습니다")

    await db.delete(api_key)
    await db.flush()
    return {"message": "API 키가 삭제되었습니다"}
