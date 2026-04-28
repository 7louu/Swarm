import logging

import httpx


class TelegramClient:
    def __init__(self, bot_token: str, chat_id: str):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.base_url = f"https://api.telegram.org/bot{bot_token}"
        self.http_client = httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=5.0))

    async def set_webhook(self, webhook_url: str, secret_token: str) -> bool:
        url = f"{self.base_url}/setWebhook"
        try:
            response = await self.http_client.post(
                url,
                json={
                    "url": webhook_url,
                    "secret_token": secret_token,
                    "allowed_updates": ["message", "callback_query"],
                },
            )
            response.raise_for_status()
            result = response.json()
            if result.get("ok"):
                logging.info(f"Telegram webhook set successfully: {webhook_url}")
                return True
            logging.error(f"Telegram webhook setup failed: {result}")
            return False

        except httpx.HTTPStatusError as e:
            logging.error(
                "Failed to set Telegram webhook: HTTP %s — %s",
                e.response.status_code,
                e.response.text,
            )
            return False
        except httpx.RequestError as e:
            logging.warning(
                "Failed to set Telegram webhook (network unreachable): %s: %s",
                type(e).__name__,
                e,
            )
            return False

    async def send_draft_for_approval(
        self, draft_id: str, content: str, hashtags: list[str], platform: str
    ) -> dict | None:
        url = f"{self.base_url}/sendMessage"
        text = f"<b>New Draft for Approval</b>\n<b>Platform:</b> {platform}\n\n{content}\n\n{' '.join(hashtags)}"
        inline_keyboard = {
            "inline_keyboard": [
                [
                    {"text": "Approve", "callback_data": f"approve:{draft_id}"},
                    {"text": "Reject", "callback_data": f"reject:{draft_id}"},
                ]
            ]
        }

        try:
            response = await self.http_client.post(
                url,
                json={
                    "chat_id": self.chat_id,
                    "text": text,
                    "parse_mode": "HTML",
                    "reply_markup": inline_keyboard,
                },
            )
            response.raise_for_status()
            result = response.json()
            if result.get("ok"):
                logging.info(f"Draft {draft_id} sent to Telegram for approval")
                return result.get("result")
            logging.error(f"Failed to send draft to Telegram: {result}")
            return None

        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logging.error(f"Failed to send draft {draft_id} to Telegram: {e}")
            return None

    async def edit_message_text(
        self, chat_id: str, message_id: int, text: str, reply_markup: dict | None = None
    ) -> bool:
        url = f"{self.base_url}/editMessageText"
        payload = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": "HTML",
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup

        try:
            response = await self.http_client.post(url, json=payload)
            response.raise_for_status()
            return response.json().get("ok", False)

        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logging.error(f"Failed to edit Telegram message {message_id}: {e}")
            return False

    async def send_message(self, chat_id: str, text: str) -> dict | None:
        url = f"{self.base_url}/sendMessage"
        try:
            response = await self.http_client.post(url, json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"})
            response.raise_for_status()
            result = response.json()
            if result.get("ok"):
                return result.get("result")
            return None

        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logging.error(f"Failed to send Telegram message: {e}")
            return None

    async def answer_callback_query(self, callback_query_id: str, text: str | None = None) -> bool:
        url = f"{self.base_url}/answerCallbackQuery"
        payload = {"callback_query_id": callback_query_id}
        if text:
            payload["text"] = text

        try:
            response = await self.http_client.post(url, json=payload)
            response.raise_for_status()
            return response.json().get("ok", False)

        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logging.error(f"Failed to answer callback query: {e}")
            return False

    async def close(self) -> None:
        await self.http_client.aclose()
