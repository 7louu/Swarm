from fastapi import Response

from swarm.api.auth.config import AuthConfig

REFRESH_COOKIE_PATH = "/api/auth"


def set_session_cookie(response: Response, token: str, config: AuthConfig) -> None:
    """Set the httpOnly access-token cookie on the response."""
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
    """Clear the access-token cookie (on logout)."""
    response.delete_cookie(
        key=config.cookie_name,
        path="/",
        domain=config.cookie_domain,
        httponly=True,
        secure=config.cookie_secure,
        samesite=config.cookie_samesite,
    )


def set_refresh_cookie(response: Response, token: str, config: AuthConfig) -> None:
    """Set the httpOnly refresh-token cookie scoped to ``/api/auth``."""
    response.set_cookie(
        key=config.refresh_cookie_name,
        value=token,
        max_age=config.refresh_token_expire_days * 24 * 60 * 60,
        httponly=True,
        secure=config.cookie_secure,
        samesite=config.cookie_samesite,
        domain=config.cookie_domain,
        path=REFRESH_COOKIE_PATH,
    )


def clear_refresh_cookie(response: Response, config: AuthConfig) -> None:
    """Clear the refresh-token cookie."""
    response.delete_cookie(
        key=config.refresh_cookie_name,
        path=REFRESH_COOKIE_PATH,
        domain=config.cookie_domain,
        httponly=True,
        secure=config.cookie_secure,
        samesite=config.cookie_samesite,
    )
