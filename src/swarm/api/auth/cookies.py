"""Helpers for setting and clearing the auth session cookie."""

from fastapi import Response

from swarm.api.auth.config import AuthConfig


def set_session_cookie(response: Response, token: str, config: AuthConfig) -> None:
    """Set the httpOnly session cookie on the response.

    The cookie's `max_age` matches the JWT expiry so the browser discards it
    when the token expires. The cookie is `HttpOnly` (not readable from JS),
    `Secure` in production, and `SameSite=Lax` by default.
    """
    response.set_cookie(
        key=config.cookie_name,
        value=token,
        max_age=config.access_token_expire_minutes * 60,
        httponly=True,
        secure=config.cookie_secure,
        samesite=config.cookie_samesite,
        domain=config.cookie_domain,
        path="/",
    )


def clear_session_cookie(response: Response, config: AuthConfig) -> None:
    """Clear the session cookie (on logout)."""
    response.delete_cookie(
        key=config.cookie_name,
        path="/",
        domain=config.cookie_domain,
        httponly=True,
        secure=config.cookie_secure,
        samesite=config.cookie_samesite,
    )
