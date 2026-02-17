"""Market data routes - proxies Upbit public API."""
import json

from fastapi import APIRouter, Depends, Query
from app.database import get_redis

router = APIRouter(prefix="/market", tags=["시장 데이터"])


@router.get("/tickers")
async def get_tickers(
    markets: str = Query("KRW-BTC,KRW-ETH,KRW-XRP"),
    redis=Depends(get_redis),
):
    """Get current ticker data. Cached in Redis for 5 seconds."""
    cache_key = f"tickers:{markets}"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    import httpx
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            "https://api.upbit.com/v1/ticker",
            params={"markets": markets},
        )
        data = resp.json()

    await redis.set(cache_key, json.dumps(data), ex=5)
    return data


@router.get("/candles/{market}")
async def get_candles(
    market: str,
    interval: str = Query("minutes/1"),
    count: int = Query(200, le=200),
    redis=Depends(get_redis),
):
    """Get OHLCV candle data from Upbit."""
    cache_key = f"candles:{market}:{interval}:{count}"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    import httpx
    url = f"https://api.upbit.com/v1/candles/{interval}"
    async with httpx.AsyncClient() as client:
        resp = await client.get(url, params={"market": market, "count": count})
        data = resp.json()

    ttl = 10 if "minutes" in interval else 60
    await redis.set(cache_key, json.dumps(data), ex=ttl)
    return data


@router.get("/orderbook/{market}")
async def get_orderbook(
    market: str,
    redis=Depends(get_redis),
):
    """Get orderbook data."""
    cache_key = f"orderbook:{market}"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    import httpx
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            "https://api.upbit.com/v1/orderbook",
            params={"markets": market},
        )
        data = resp.json()

    await redis.set(cache_key, json.dumps(data), ex=3)
    return data


@router.get("/markets")
async def get_markets(redis=Depends(get_redis)):
    """Get all available KRW markets."""
    cache_key = "markets:krw"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    import httpx
    async with httpx.AsyncClient() as client:
        resp = await client.get("https://api.upbit.com/v1/market/all")
        all_markets = resp.json()

    krw_markets = [m for m in all_markets if m["market"].startswith("KRW-")]
    await redis.set(cache_key, json.dumps(krw_markets), ex=300)
    return krw_markets
