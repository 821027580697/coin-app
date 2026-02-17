"""Market data routes — proxies Upbit public API with robust error handling."""
import json
import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from app.database import get_redis

logger = logging.getLogger("coinbot.market")

router = APIRouter(prefix="/market", tags=["시장 데이터"])

UPBIT_BASE = "https://api.upbit.com/v1"
UPBIT_TIMEOUT = 10.0


async def _fetch_upbit(path: str, params: dict = None) -> list | dict:
    """Shared Upbit API fetcher with timeout and error handling."""
    try:
        async with httpx.AsyncClient(timeout=UPBIT_TIMEOUT) as client:
            resp = await client.get(f"{UPBIT_BASE}{path}", params=params)
            resp.raise_for_status()
            return resp.json()
    except httpx.TimeoutException:
        logger.error(f"Upbit API timeout: {path}")
        raise HTTPException(status_code=504, detail="업비트 API 응답 시간 초과")
    except httpx.HTTPStatusError as e:
        logger.error(f"Upbit API error: {path} {e.response.status_code}")
        raise HTTPException(
            status_code=502,
            detail=f"업비트 API 오류 (HTTP {e.response.status_code})",
        )
    except httpx.ConnectError:
        logger.error(f"Upbit API connection failed: {path}")
        raise HTTPException(status_code=502, detail="업비트 API 연결 실패")
    except Exception as e:
        logger.error(f"Upbit API unexpected error: {path} — {e}")
        raise HTTPException(status_code=502, detail="업비트 API 통신 오류")


@router.get("/tickers")
async def get_tickers(
    markets: str = Query("KRW-BTC,KRW-ETH,KRW-XRP"),
    redis=Depends(get_redis),
):
    """Get current ticker data. Cached in Redis for 3 seconds."""
    for m in markets.split(","):
        if "-" not in m.strip():
            raise HTTPException(status_code=400, detail=f"잘못된 마켓 형식: {m}")

    cache_key = f"tickers:{markets}"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    data = await _fetch_upbit("/ticker", {"markets": markets})
    await redis.set(cache_key, json.dumps(data), ex=3)
    return data


@router.get("/candles/{market}")
async def get_candles(
    market: str,
    interval: str = Query("minutes/1"),
    count: int = Query(200, ge=1, le=200),
    redis=Depends(get_redis),
):
    """Get OHLCV candle data from Upbit."""
    valid_intervals = [
        "minutes/1", "minutes/3", "minutes/5", "minutes/10",
        "minutes/15", "minutes/30", "minutes/60", "minutes/240",
        "days", "weeks", "months",
    ]
    if interval not in valid_intervals:
        raise HTTPException(status_code=400, detail=f"지원하지 않는 캔들 주기: {interval}")

    cache_key = f"candles:{market}:{interval}:{count}"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    data = await _fetch_upbit(f"/candles/{interval}", {"market": market, "count": count})
    ttl = 5 if "minutes" in interval else 60
    await redis.set(cache_key, json.dumps(data), ex=ttl)
    return data


@router.get("/orderbook/{market}")
async def get_orderbook(market: str, redis=Depends(get_redis)):
    """Get orderbook data. Cached for 2 seconds."""
    cache_key = f"orderbook:{market}"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    data = await _fetch_upbit("/orderbook", {"markets": market})
    await redis.set(cache_key, json.dumps(data), ex=2)
    return data


@router.get("/markets")
async def get_markets(
    quote: str = Query("KRW", description="기준 통화 (KRW, BTC, USDT)"),
    redis=Depends(get_redis),
):
    """Get all available markets for a given quote currency."""
    cache_key = f"markets:{quote}"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    all_markets = await _fetch_upbit("/market/all")
    filtered = [m for m in all_markets if m["market"].startswith(f"{quote}-")]
    await redis.set(cache_key, json.dumps(filtered), ex=300)
    return filtered


@router.get("/trades/{market}")
async def get_recent_trades(
    market: str,
    count: int = Query(50, ge=1, le=200),
    redis=Depends(get_redis),
):
    """Get recent trade ticks for a market."""
    cache_key = f"trades_tick:{market}:{count}"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    data = await _fetch_upbit("/trades/ticks", {"market": market, "count": count})
    await redis.set(cache_key, json.dumps(data), ex=3)
    return data
