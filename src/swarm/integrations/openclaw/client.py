import httpx
import logging


class OpenClawClient:
    def __init__(self, webhook_url: str, webhook_token: str, telegram_chat_id: str):
        self.webhook_url = webhook_url
        self.webhook_token = webhook_token
        self.telegram_chat_id = telegram_chat_id
        self.http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(30.0, connect=5.0),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.webhook_token}"
            }
        )

    async def send_draft_for_approval(self, draft_id: str, content: str, hashtags: list[str], platform: str) -> bool:
        url = f"{self.webhook_url}/hooks/agent"
        message = (
            f"A new content draft needs your approval.\n\n"
            f"Draft ID: {draft_id}\n"
            f"Platform: {platform}\n\n"
            f"Content:\n{content}\n\n"
            f"Hashtags: {' '.join(hashtags)}\n\n"
            f"Please approve or reject this draft."
        )

        try:
            response = await self.http_client.post(
                url,
                json={
                    "message": message,
                    "name": "Swarm",
                    "deliver": True,
                    "channel": "telegram",
                    "to": self.telegram_chat_id
                }
            )
            response.raise_for_status()
            logging.info(f"Draft {draft_id} sent to OpenClaw for approval")
            return True

        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logging.error(f"Failed to send draft {draft_id} to OpenClaw: {e}")
            return False

    async def close(self) -> None:
        await self.http_client.aclose()
