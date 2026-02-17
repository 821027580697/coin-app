"""WebSocket endpoints for real-time data streaming.

Channels:
- /ws/ticker/{market}    — Real-time ticker updates
- /ws/orderbook/{market} — Real-time orderbook updates
- /ws/trades/{user_id}   — User trade notifications (authenticated)
"""
import asyncio
import json
import logging
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from jose import JWTError, jwt

from app.config import get_settings
from app.database import redis_client
from app.services.upbit import get_ticker

logger = logging.getLogger("coinbot.websocket")
settings = get_settings()

router = APIRouter(tags=["WebSocket"])


class ConnectionManager:
    """Manages active WebSocket connections grouped by channel."""

    def __init__(self):
        self.active_connections: dict[str, list[WebSocket]] = {}

    async def connect(self, channel: str, websocket: WebSocket):
        await websocket.accept()
        if channel not in self.active_connections:
            self.active_connections[channel] = []
        self.active_connections[channel].append(websocket)
        logger.info(f"WS connected: {channel} (total: {len(self.active_connections[channel])})")

    def disconnect(self, channel: str, websocket: WebSocket):
        if channel in self.active_connections:
            self.active_connections[channel] = [
                ws for ws in self.active_connections[channel] if ws != websocket
            ]
            if not self.active_connections[channel]:
                del self.active_connections[channel]
        logger.info(f"WS disconnected: {channel}")

    async def broadcast(self, channel: str, data: dict):
        if channel not in self.active_connections:
            return
        dead = []
        for ws in self.active_connections[channel]:
            try:
                await ws.send_json(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(channel, ws)

    def get_active_channels(self) -> list[str]:
        return list(self.active_connections.keys())

    def count(self, channel: str) -> int:
        return len(self.active_connections.get(channel, []))


manager = ConnectionManager()


def verify_ws_token(token: str) -> Optional[int]:
    """Verify JWT token for authenticated WebSocket connections."""
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        if payload.get("type") != "access":
            return None
        user_id = payload.get("sub")
        return int(user_id) if user_id else None
    except (JWTError, ValueError):
        return None


@router.websocket("/ws/ticker/{market}")
async def ws_ticker(websocket: WebSocket, market: str):
    """Stream real-time ticker data for a given market.

    Sends updates every 2 seconds with current price info.
    """
    channel = f"ticker:{market}"
    await manager.connect(channel, websocket)
    try:
        while True:
            try:
                # Check Redis cache first
                cached = await redis_client.get(f"tickers:{market}")
                if cached:
                    data = json.loads(cached)
                else:
                    data = await get_ticker(market)
                    if data:
                        await redis_client.set(
                            f"tickers:{market}", json.dumps(data), ex=3
                        )

                if data:
                    ticker = data[0] if isinstance(data, list) else data
                    await websocket.send_json({
                        "type": "ticker",
                        "market": market,
                        "data": {
                            "trade_price": ticker.get("trade_price"),
                            "signed_change_rate": ticker.get("signed_change_rate"),
                            "signed_change_price": ticker.get("signed_change_price"),
                            "acc_trade_volume_24h": ticker.get("acc_trade_volume_24h"),
                            "high_price": ticker.get("high_price"),
                            "low_price": ticker.get("low_price"),
                            "timestamp": ticker.get("timestamp"),
                        },
                    })
            except WebSocketDisconnect:
                raise
            except Exception as e:
                logger.error(f"WS ticker error for {market}: {e}")

            await asyncio.sleep(2)
    except WebSocketDisconnect:
        manager.disconnect(channel, websocket)


@router.websocket("/ws/orderbook/{market}")
async def ws_orderbook(websocket: WebSocket, market: str):
    """Stream real-time orderbook data."""
    channel = f"orderbook:{market}"
    await manager.connect(channel, websocket)
    try:
        while True:
            try:
                import httpx
                cached = await redis_client.get(f"orderbook:{market}")
                if cached:
                    data = json.loads(cached)
                else:
                    async with httpx.AsyncClient(timeout=5.0) as client:
                        resp = await client.get(
                            "https://api.upbit.com/v1/orderbook",
                            params={"markets": market},
                        )
                        data = resp.json()
                    await redis_client.set(f"orderbook:{market}", json.dumps(data), ex=2)

                if data:
                    await websocket.send_json({
                        "type": "orderbook",
                        "market": market,
                        "data": data[0] if isinstance(data, list) else data,
                    })
            except WebSocketDisconnect:
                raise
            except Exception as e:
                logger.error(f"WS orderbook error: {e}")

            await asyncio.sleep(3)
    except WebSocketDisconnect:
        manager.disconnect(channel, websocket)


@router.websocket("/ws/user")
async def ws_user_notifications(websocket: WebSocket, token: str = Query(...)):
    """Authenticated WebSocket for user-specific notifications.

    Streams: trade executions, strategy status changes, alert triggers.
    Requires JWT token as query parameter.
    """
    user_id = verify_ws_token(token)
    if user_id is None:
        await websocket.close(code=4001, reason="인증 실패")
        return

    channel = f"user:{user_id}"
    await manager.connect(channel, websocket)
    try:
        while True:
            # Check Redis pub/sub for user-specific events
            event = await redis_client.get(f"user_event:{user_id}")
            if event:
                await websocket.send_json(json.loads(event))
                await redis_client.delete(f"user_event:{user_id}")

            # Send heartbeat
            await websocket.send_json({"type": "heartbeat", "user_id": user_id})
            await asyncio.sleep(5)
    except WebSocketDisconnect:
        manager.disconnect(channel, websocket)


# Helper: push event to user channel from anywhere in the backend
async def push_user_event(user_id: int, event_type: str, data: dict):
    """Push an event to a user's WebSocket channel via Redis."""
    event = json.dumps({"type": event_type, **data})
    await redis_client.set(f"user_event:{user_id}", event, ex=30)
    # Also try direct broadcast if connected
    await manager.broadcast(f"user:{user_id}", {"type": event_type, **data})
