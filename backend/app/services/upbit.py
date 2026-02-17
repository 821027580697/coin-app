"""Upbit exchange API client with authenticated + public endpoints."""
import hashlib
import uuid
from urllib.parse import urlencode

import httpx
import jwt as pyjwt

from app.utils.encryption import decrypt


class UpbitClient:
    BASE_URL = "https://api.upbit.com/v1"

    def __init__(self, encrypted_access_key: str, encrypted_secret_key: str):
        self.access_key = decrypt(encrypted_access_key)
        self.secret_key = decrypt(encrypted_secret_key)

    def _create_token(self, query: dict = None) -> str:
        payload = {
            "access_key": self.access_key,
            "nonce": str(uuid.uuid4()),
        }
        if query:
            query_string = urlencode(query).encode()
            m = hashlib.sha512()
            m.update(query_string)
            payload["query_hash"] = m.hexdigest()
            payload["query_hash_alg"] = "SHA512"

        return pyjwt.encode(payload, self.secret_key, algorithm="HS256")

    def _headers(self, query: dict = None) -> dict:
        token = self._create_token(query)
        return {"Authorization": f"Bearer {token}"}

    async def get_accounts(self) -> list[dict]:
        """Get account balances."""
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.BASE_URL}/accounts",
                headers=self._headers(),
            )
            resp.raise_for_status()
            return resp.json()

    async def place_order(
        self,
        market: str,
        side: str,
        volume: float = None,
        price: float = None,
        ord_type: str = "limit",
    ) -> dict:
        """Place an order on Upbit.

        Args:
            market: e.g. "KRW-BTC"
            side: "bid" (buy) or "ask" (sell)
            volume: Amount of crypto
            price: Price in KRW (for limit orders) or total KRW (for market buy)
            ord_type: "limit", "price" (market buy), "market" (market sell)
        """
        params = {
            "market": market,
            "side": side,
            "ord_type": ord_type,
        }
        if volume is not None:
            params["volume"] = str(volume)
        if price is not None:
            params["price"] = str(price)

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.BASE_URL}/orders",
                json=params,
                headers=self._headers(params),
            )
            resp.raise_for_status()
            return resp.json()

    async def cancel_order(self, order_uuid: str) -> dict:
        """Cancel a pending order."""
        params = {"uuid": order_uuid}
        async with httpx.AsyncClient() as client:
            resp = await client.delete(
                f"{self.BASE_URL}/order",
                params=params,
                headers=self._headers(params),
            )
            resp.raise_for_status()
            return resp.json()

    async def get_order(self, order_uuid: str) -> dict:
        """Get order status."""
        params = {"uuid": order_uuid}
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.BASE_URL}/order",
                params=params,
                headers=self._headers(params),
            )
            resp.raise_for_status()
            return resp.json()

    async def get_chance(self, market: str) -> dict:
        """Get order chance (available balance, fees, etc.)."""
        params = {"market": market}
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.BASE_URL}/orders/chance",
                params=params,
                headers=self._headers(params),
            )
            resp.raise_for_status()
            return resp.json()


# ===== Public API (no auth needed) =====

async def get_ticker(markets: str) -> list[dict]:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"https://api.upbit.com/v1/ticker",
            params={"markets": markets},
        )
        return resp.json()


async def get_candles(market: str, interval: str = "minutes/1", count: int = 200) -> list[dict]:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"https://api.upbit.com/v1/candles/{interval}",
            params={"market": market, "count": count},
        )
        return resp.json()
