"""Notification service for Telegram and KakaoTalk."""
import logging
import httpx

from app.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)


class NotificationService:
    async def send_telegram(self, chat_id: str, message: str) -> bool:
        """Send a message via Telegram Bot API."""
        if not settings.telegram_bot_token:
            logger.warning("Telegram bot token not configured")
            return False

        try:
            url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
            async with httpx.AsyncClient() as client:
                resp = await client.post(url, json={
                    "chat_id": chat_id,
                    "text": message,
                    "parse_mode": "HTML",
                })
                resp.raise_for_status()
                return True
        except Exception as e:
            logger.error(f"Telegram send failed: {e}")
            return False

    async def send_kakao(self, access_token: str, message: str) -> bool:
        """Send a KakaoTalk message to self via Kakao API."""
        if not access_token:
            logger.warning("Kakao access token not provided")
            return False

        try:
            url = "https://kapi.kakao.com/v2/api/talk/memo/default/send"
            template = {
                "object_type": "text",
                "text": message,
                "link": {
                    "web_url": settings.frontend_url,
                    "mobile_web_url": settings.frontend_url,
                },
            }
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    url,
                    headers={"Authorization": f"Bearer {access_token}"},
                    data={"template_object": str(template)},
                )
                resp.raise_for_status()
                return True
        except Exception as e:
            logger.error(f"KakaoTalk send failed: {e}")
            return False

    async def notify_user(
        self,
        channel: str,
        message: str,
        telegram_chat_id: str = None,
        kakao_token: str = None,
    ) -> bool:
        """Send notification via specified channel."""
        if channel == "telegram" and telegram_chat_id:
            return await self.send_telegram(telegram_chat_id, message)
        elif channel == "kakao" and kakao_token:
            return await self.send_kakao(kakao_token, message)
        elif channel == "all":
            results = []
            if telegram_chat_id:
                results.append(await self.send_telegram(telegram_chat_id, message))
            if kakao_token:
                results.append(await self.send_kakao(kakao_token, message))
            return any(results)
        return False

    def format_trade_alert(
        self,
        action: str,
        market: str,
        price: float,
        volume: float,
        strategy_name: str,
        reason: str,
    ) -> str:
        side = "매수" if action == "buy" else "매도"
        return (
            f"<b>[{side} 알림]</b>\n"
            f"마켓: {market}\n"
            f"가격: {price:,.0f}원\n"
            f"수량: {volume:.8f}\n"
            f"전략: {strategy_name}\n"
            f"사유: {reason}"
        )

    def format_risk_alert(self, message: str) -> str:
        return f"<b>[위험 경고]</b>\n{message}"
