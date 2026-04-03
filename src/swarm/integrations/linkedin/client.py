import httpx
from urllib.parse import urlencode
import logging

class LinkedinClient:
    def __init__(self, client_id: str, client_secret: str, redirect_uri: str):
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self.http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(30.0, connect=5.0),
            headers={
                "Content-Type": "application/json",
                "X-Restli-Protocol-Version": "2.0.0"
            }
        )

    def get_auth_url(self, state: str) -> str:
        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "state": state,
            "scope": "openid profile w_member_social"
        }
        query_string = urlencode(params)
        auth_url = f"https://www.linkedin.com/oauth/v2/authorization?{query_string}"
        return auth_url

    async def exchange_code_for_token(self, code: str) -> dict | None:
        token_url = "https://www.linkedin.com/oauth/v2/accessToken"
        try:
            response = await self.http_client.post(
                token_url,
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": self.redirect_uri,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"}
            )
            response.raise_for_status()
            return response.json()

        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logging.error(f"Failed to exchange code for token: {e}")
            return None

    async def refresh_access_token(self, refresh_token: str) -> dict | None:
        token_url = "https://www.linkedin.com/oauth/v2/accessToken"
        try:
            response = await self.http_client.post(
                token_url,
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_token,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"}
            )
            response.raise_for_status()
            return response.json()

        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logging.error(f"Failed to refresh access token: {e}")
            return None

    async def post_on_linkedin(self, access_token: str, author_urn: str, content: str) -> dict | None:
        api_url = "https://api.linkedin.com/v2/ugcPosts"
        try:
            response = await self.http_client.post(
                api_url,
                json={
                    "author": author_urn,
                    "lifecycleState": "PUBLISHED",
                    "specificContent": {
                        "com.linkedin.ugc.ShareContent": {
                            "shareCommentary": {
                                "text": content
                            },
                            "shareMediaCategory": "NONE"
                        }
                    },
                    "visibility": {
                        "com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"
                    }
                },
                headers={
                    "Authorization": f"Bearer {access_token}"
                }
            )
            response.raise_for_status()
            return response.json()

        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logging.error(f"Failed to post on LinkedIn: {e}")
            return None

    async def close(self) -> None:
        await self.http_client.aclose()