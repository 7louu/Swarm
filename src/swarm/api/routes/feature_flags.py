"""Feature flag admin API (super-admin only).

Implements the simplified v1 design from remaining.md L6b:
platform-wide agent on/off toggles. Per-user / percentage / env
rollouts are deferred.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import require_super_admin
from swarm.api.models.feature_flag import (
    FeatureFlagListResponse,
    FeatureFlagResponse,
    FeatureFlagUpdateRequest,
)
from swarm.api.services.audit import record_audit
from swarm.api.services.feature_flags import AGENT_FLAG_KEYS, FeatureFlagService
from swarm.database.models.feature_flag import FeatureFlag
from swarm.database.models.user import User
from swarm.database.session import get_session

router = APIRouter()


def _to_response(flag: FeatureFlag) -> FeatureFlagResponse:
    return FeatureFlagResponse(
        key=flag.key,
        enabled=flag.enabled,
        description=flag.description,
        updated_at=flag.updated_at,
    )


@router.get("/admin/feature-flags", response_model=FeatureFlagListResponse)
async def list_feature_flags(
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(require_super_admin),
) -> FeatureFlagListResponse:
    result = await session.execute(select(FeatureFlag).order_by(FeatureFlag.key))
    flags = result.scalars().all()
    return FeatureFlagListResponse(flags=[_to_response(flag) for flag in flags])


@router.patch("/admin/feature-flags/{flag_key}", response_model=FeatureFlagResponse)
async def update_feature_flag(
    flag_key: str,
    body: FeatureFlagUpdateRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_super_admin),
) -> FeatureFlagResponse:
    if flag_key not in AGENT_FLAG_KEYS:
        raise HTTPException(status_code=404, detail="Unknown feature flag")

    result = await session.execute(select(FeatureFlag).where(FeatureFlag.key == flag_key))
    flag = result.scalar_one_or_none()
    if flag is None:
        raise HTTPException(status_code=404, detail="Feature flag not found")

    previous_enabled = flag.enabled
    flag.enabled = body.enabled
    session.add(flag)

    if previous_enabled != body.enabled:
        await record_audit(
            session,
            actor=current_user,
            action="flag.toggle",
            entity_type="feature_flag",
            metadata={
                "key": flag_key,
                "from": previous_enabled,
                "to": body.enabled,
            },
        )

    await session.commit()
    await session.refresh(flag)

    service: FeatureFlagService | None = getattr(request.app.state, "feature_flag_service", None)
    if service is not None:
        service.invalidate_cache()

    logging.info(
        "Feature flag updated by super-admin",
        extra={
            "flag_key": flag_key,
            "enabled": body.enabled,
            "actor_user_id": str(current_user.id),
        },
    )
    return _to_response(flag)
