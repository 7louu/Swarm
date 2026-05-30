import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.config import get_auth_config
from swarm.api.auth.cookies import (
    clear_refresh_cookie,
    clear_session_cookie,
    set_refresh_cookie,
    set_session_cookie,
)
from swarm.api.auth.dependencies import (
    get_current_user,
    rate_limit_login,
    rate_limit_resend_verification,
    rate_limit_signup,
    require_admin,
)
from swarm.api.auth.email_verification import (
    create_email_verification_token,
    decode_email_verification_token,
)
from swarm.api.auth.google_oauth import (
    OAUTH_STATE_COOKIE,
    OAUTH_STATE_TTL_MINUTES,
    build_authorize_url,
    create_oauth_state_token,
    exchange_code_for_userinfo,
    get_google_oauth_config,
    is_google_oauth_configured,
    verify_oauth_state_token,
)
from swarm.api.auth.refresh_tokens import (
    find_refresh_token,
    issue_refresh_token,
    revoke_all_for_user,
    revoke_refresh_token,
)
from swarm.api.auth.security import create_access_token, hash_password, verify_password
from swarm.api.models.auth import (
    AuthProvidersResponse,
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    ResendVerificationRequest,
    SignupRequest,
    UpdateProfileRequest,
    UserResponse,
)
from swarm.database.models.user import AuthProvider, User, UserRole
from swarm.database.session import get_session

router = APIRouter()


@router.get("/auth/providers", response_model=AuthProvidersResponse)
async def get_auth_providers() -> AuthProvidersResponse:
    """Public: lists which auth providers / policies are enabled on this backend."""
    auth_config = get_auth_config()
    return AuthProvidersResponse(
        google_enabled=is_google_oauth_configured(),
        email_verification_required=auth_config.require_email_verification,
    )


@router.post("/auth/login", response_model=LoginResponse)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
    _rate_limit: None = Depends(rate_limit_login),
) -> LoginResponse:
    statement = await session.execute(select(User).where(User.email == body.email))
    user = statement.scalars().first()

    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )

    auth_config = get_auth_config()
    if auth_config.require_email_verification and user.auth_provider == AuthProvider.LOCAL and not user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email not verified. Please check your inbox for the verification link.",
        )

    token = create_access_token(str(user.id), user.role.value)
    set_session_cookie(response, token, auth_config)

    raw_refresh, _row = await issue_refresh_token(
        session,
        user.id,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    await session.commit()
    set_refresh_cookie(response, raw_refresh, auth_config)

    return LoginResponse(access_token=token)


@router.post("/auth/signup", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def signup(
    body: SignupRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    _rate_limit: None = Depends(rate_limit_signup),
) -> UserResponse:
    """Public self-serve signup: creates a local user and sends a verification email."""
    normalized_email = body.email.lower()

    result = await session.execute(select(User).where(User.email == normalized_email))
    if result.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )

    new_user = User(
        email=normalized_email,
        password_hash=hash_password(body.password),
        display_name=body.display_name,
        role=UserRole.USER,
        auth_provider=AuthProvider.LOCAL,
        email_verified=False,
        google_linked=False,
    )
    session.add(new_user)
    await session.commit()
    await session.refresh(new_user)

    email_service = getattr(request.app.state, "email_service", None)
    if email_service is not None:
        token = create_email_verification_token(new_user.id)
        frontend_url = get_google_oauth_config().frontend_url.rstrip("/")
        verification_url = f"{frontend_url}/verify/{token}"
        try:
            await email_service.send_verification_email(new_user.email, verification_url)
        except Exception:
            logging.exception("Failed to send verification email to %s", new_user.email)

    logging.info("Public signup: user=%s", new_user.email)
    return UserResponse.model_validate(new_user)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
    _user: User = Depends(get_current_user),
) -> Response:
    auth_config = get_auth_config()
    refresh_cookie = request.cookies.get(auth_config.refresh_cookie_name)
    if refresh_cookie:
        await revoke_refresh_token(session, refresh_cookie)
        await session.commit()
    clear_session_cookie(response, auth_config)
    clear_refresh_cookie(response, auth_config)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/auth/refresh", response_model=LoginResponse)
async def refresh(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> LoginResponse:
    auth_config = get_auth_config()
    raw = request.cookies.get(auth_config.refresh_cookie_name)
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing refresh token",
        )

    def _unauth_with_cleared_cookies(detail: str) -> JSONResponse:
        resp = JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": detail},
        )
        clear_session_cookie(resp, auth_config)
        clear_refresh_cookie(resp, auth_config)
        return resp

    row = await find_refresh_token(session, raw)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    if row.revoked_at is not None:
        # Revoked-token reuse: someone replayed an old cookie. Revoke the
        # whole family and force re-login.
        await revoke_all_for_user(session, row.user_id)
        await session.commit()
        return _unauth_with_cleared_cookies("Refresh token reuse detected")

    if not row.is_active:
        return _unauth_with_cleared_cookies("Refresh token expired")

    user_result = await session.execute(select(User).where(User.id == row.user_id))
    user = user_result.scalars().first()
    if user is None or not user.is_active:
        return _unauth_with_cleared_cookies("User unavailable")

    new_raw, _new_row = await issue_refresh_token(
        session,
        user.id,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
        replaces=row,
    )
    await session.commit()

    access_token = create_access_token(str(user.id), user.role.value)
    set_session_cookie(response, access_token, auth_config)
    set_refresh_cookie(response, new_raw, auth_config)
    return LoginResponse(access_token=access_token)


@router.post("/auth/register", response_model=UserResponse, status_code=201)
async def register(
    body: RegisterRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_admin),
) -> UserResponse:
    if body.role == UserRole.PLATFORM_ADMIN and current_user.role != UserRole.PLATFORM_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only platform admins can create platform admin accounts",
        )

    if body.role == UserRole.ADMIN and current_user.role != UserRole.PLATFORM_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only platform admins can create admin accounts",
        )

    statement = await session.execute(select(User).where(User.email == body.email))
    if statement.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )

    new_user = User(
        email=body.email,
        password_hash=hash_password(body.password),
        display_name=body.display_name,
        role=body.role,
    )
    session.add(new_user)
    await session.commit()
    await session.refresh(new_user)

    logging.info("User %s created by %s with role %s", new_user.email, current_user.email, new_user.role.value)
    return UserResponse.model_validate(new_user)


@router.get("/auth/me", response_model=UserResponse)
async def get_me(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> UserResponse:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    last_seen = current_user.last_seen_at
    if last_seen is None or (now - last_seen) > timedelta(seconds=60):
        try:
            current_user.last_seen_at = now
            session.add(current_user)
            await session.commit()
            await session.refresh(current_user)
        except Exception:
            logging.warning("last_seen_at update failed for user %s", current_user.id)
            await session.rollback()
    return UserResponse.model_validate(current_user)


@router.patch("/auth/me", response_model=UserResponse)
async def update_me(
    body: UpdateProfileRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    update_data = body.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="No fields to update",
        )

    if "password" in update_data:
        update_data["password_hash"] = hash_password(update_data.pop("password"))

    for key, value in update_data.items():
        setattr(current_user, key, value)

    session.add(current_user)
    await session.commit()
    await session.refresh(current_user)

    return UserResponse.model_validate(current_user)


@router.get("/auth/google/login")
async def google_login() -> RedirectResponse:
    """Start the Google OAuth flow. Sets a short-lived state cookie and redirects to Google."""
    google_config = get_google_oauth_config()
    state = create_oauth_state_token()
    auth_config = get_auth_config()
    response = RedirectResponse(url=build_authorize_url(state, google_config))
    response.set_cookie(
        key=OAUTH_STATE_COOKIE,
        value=state,
        max_age=OAUTH_STATE_TTL_MINUTES * 60,
        httponly=True,
        secure=auth_config.cookie_secure,
        samesite="lax",
        path="/",
    )
    return response


@router.get("/auth/google/callback")
async def google_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    oauth_state_cookie: str | None = Cookie(default=None, alias=OAUTH_STATE_COOKIE),
    session: AsyncSession = Depends(get_session),
) -> RedirectResponse:
    """Handle Google's redirect back: verify state, exchange code, merge or create user, set session cookie."""
    google_config = get_google_oauth_config()
    auth_config = get_auth_config()

    if error:
        # Map Google's error codes to safe messages — do not reflect the raw param value
        _SAFE_GOOGLE_ERRORS = {"access_denied", "temporarily_unavailable", "server_error"}
        safe_error = error if error in _SAFE_GOOGLE_ERRORS else "oauth_error"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Google OAuth error: {safe_error}")
    if not code or not state:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing code or state parameter")
    if not oauth_state_cookie or oauth_state_cookie != state:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OAuth state mismatch")
    verify_oauth_state_token(state)

    userinfo = await exchange_code_for_userinfo(code, google_config)
    email = userinfo["email"].lower()
    display_name = userinfo.get("name") or userinfo.get("given_name")

    result = await session.execute(select(User).where(User.email == email))
    user = result.scalars().first()

    if user is None:
        is_new_user = True
        user = User(
            email=email,
            password_hash=None,
            display_name=display_name,
            role=UserRole.USER,
            auth_provider=AuthProvider.GOOGLE,
            google_linked=True,
            email_verified=True,
        )
        session.add(user)
    else:
        is_new_user = False
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is deactivated",
            )
        user.google_linked = True
        user.email_verified = True
        if user.display_name is None and display_name:
            user.display_name = display_name
        session.add(user)

    await session.commit()
    await session.refresh(user)

    logging.info("Google OAuth login: user=%s provider=%s new=%s", user.email, user.auth_provider.value, is_new_user)

    frontend_base = google_config.frontend_url.rstrip("/")
    redirect_url = f"{frontend_base}/welcome" if is_new_user else google_config.frontend_url
    token = create_access_token(str(user.id), user.role.value)
    redirect = RedirectResponse(url=redirect_url)
    set_session_cookie(redirect, token, auth_config)

    raw_refresh, _row = await issue_refresh_token(
        session,
        user.id,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    await session.commit()
    set_refresh_cookie(redirect, raw_refresh, auth_config)

    redirect.delete_cookie(
        key=OAUTH_STATE_COOKIE,
        path="/",
        httponly=True,
        secure=auth_config.cookie_secure,
        samesite="lax",
    )
    return redirect


@router.get("/auth/verify/{token}")
async def verify_email(
    token: str,
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Mark the user identified by the token as email_verified.

    Called by the frontend /verify/[token] landing page after the user clicks
    the link in their verification email.
    """
    user_id = decode_email_verification_token(token)

    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification link",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )

    already_verified = user.email_verified
    if not already_verified:
        user.email_verified = True
        session.add(user)
        await session.commit()
        logging.info("Email verified: user=%s", user.email)

    return {"status": "verified", "already_verified": already_verified, "email": user.email}


@router.post("/auth/resend-verification", status_code=status.HTTP_202_ACCEPTED)
async def resend_verification(
    body: ResendVerificationRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    _rate_limit: None = Depends(rate_limit_resend_verification),
) -> dict:
    """Resend an email verification link. Always returns 202 to avoid account enumeration."""
    result = await session.execute(select(User).where(User.email == body.email.lower()))
    user = result.scalars().first()

    if user and user.is_active and not user.email_verified:
        email_service = getattr(request.app.state, "email_service", None)
        if email_service is not None:
            token = create_email_verification_token(user.id)
            frontend_url = get_google_oauth_config().frontend_url.rstrip("/")
            verification_url = f"{frontend_url}/verify/{token}"
            try:
                await email_service.send_verification_email(user.email, verification_url)
            except Exception:
                logging.exception("Failed to send verification email to %s", user.email)

    return {"status": "accepted"}
