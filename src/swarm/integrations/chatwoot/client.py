import logging
import httpx

class ChatwootClient():
    def __init__(self, base_url: str, api_key: str, account_id: int):
        self.base_url = base_url
        self.api_key = api_key
        self.account_id = account_id
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(30.0, connect=5.0),
            headers={"Content-Type": "application/json", "api_access_token": self.api_key}
        )

    async def send_message(self, conversation_id: int, message: str) -> None:
        api_url = f"{self.base_url}/api/v1/accounts/{self.account_id}/conversations/{conversation_id}/messages"

        try:
            response = await self.client.post(
            api_url,
            json = {
                    "content": message,
                    "message_type": "outgoing",
                    "private": False
                }
            )
            response.raise_for_status()

        except httpx.RequestError as e:
            logging.error(f"Failed to send message to Chatwoot: {e}")

    async def toggle_typing(self, conversation_id: int, typing_status: str) -> None:
        api_url = f"{self.base_url}/api/v1/accounts/{self.account_id}/conversations/{conversation_id}/toggle_typing_status"

        try:
            response = await self.client.post(
                api_url,
                json = {
                    "typing_status": typing_status,
                    "is_private": False
                }
            )
            response.raise_for_status()

        except httpx.RequestError as e:
            logging.error(f"Failed to send typing indicator to Chatwoot: {e}")

    async def close(self) -> None:
        await self.client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
