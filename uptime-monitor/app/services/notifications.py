import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


async def send_status_alert(
    monitor_name: str,
    url: str,
    old_status: str,
    new_status: str,
) -> None:
    """Send an alert to the notification channels configured in the environment."""
    emoji = "🟢" if new_status == "UP" else "🔴"
    message = f"{emoji} {monitor_name} is {new_status}\nURL: {url}\nPrevious status: {old_status}"

    async with httpx.AsyncClient(timeout=8.0) as client:
        if settings.slack_webhook_url:
            try:
                response = await client.post(
                    settings.slack_webhook_url,
                    json={"text": message},
                )
                response.raise_for_status()
            except httpx.HTTPError:
                logger.warning("Could not send the Slack status alert")

        if settings.telegram_bot_token and settings.telegram_chat_id:
            telegram_url = (
                f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
            )
            try:
                response = await client.post(
                    telegram_url,
                    json={"chat_id": settings.telegram_chat_id, "text": message},
                )
                response.raise_for_status()
            except httpx.HTTPError:
                # Do not print the exception because the request URL contains the bot token.
                logger.warning("Could not send the Telegram status alert")
