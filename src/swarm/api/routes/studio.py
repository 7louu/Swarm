import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user
from swarm.api.models.studio import (
    AgentPreferenceListResponse,
    AgentPreferenceResponse,
    CreateSkillRequest,
    SkillListResponse,
    UpdateAgentPreferenceRequest,
    UpdateSkillRequest,
    UserSkillResponse,
)
from swarm.database.models.user import User
from swarm.database.models.user_agent_preference import ALLOWED_AGENT_NAMES, UserAgentPreference
from swarm.database.models.user_skill import UserSkill
from swarm.database.session import get_session

router = APIRouter()

_MAX_SKILLS_PER_USER = 20


def _pref_to_response(
    agent_name: str,
    pref: UserAgentPreference | None,
) -> AgentPreferenceResponse:
    if pref is None:
        return AgentPreferenceResponse(agent_name=agent_name)
    return AgentPreferenceResponse.model_validate(pref)


@router.get("/studio/preferences", response_model=AgentPreferenceListResponse)
async def list_preferences(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> AgentPreferenceListResponse:
    result = await session.execute(select(UserAgentPreference).where(UserAgentPreference.user_id == current_user.id))
    existing = {p.agent_name: p for p in result.scalars().all()}

    preferences = [_pref_to_response(name, existing.get(name)) for name in sorted(ALLOWED_AGENT_NAMES)]
    return AgentPreferenceListResponse(preferences=preferences)


@router.patch("/studio/preferences/{agent_name}", response_model=AgentPreferenceResponse)
async def upsert_preference(
    agent_name: str,
    body: UpdateAgentPreferenceRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> AgentPreferenceResponse:
    if agent_name not in ALLOWED_AGENT_NAMES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"agent_name must be one of: {sorted(ALLOWED_AGENT_NAMES)}",
        )

    result = await session.execute(
        select(UserAgentPreference).where(
            UserAgentPreference.user_id == current_user.id,
            UserAgentPreference.agent_name == agent_name,
        )
    )
    pref = result.scalar_one_or_none()

    update_data = body.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No fields to update.",
        )

    if pref is None:
        pref = UserAgentPreference(
            user_id=current_user.id,
            agent_name=agent_name,
            **update_data,
        )
        session.add(pref)
    else:
        for key, value in update_data.items():
            setattr(pref, key, value)
        session.add(pref)

    await session.commit()
    await session.refresh(pref)
    return AgentPreferenceResponse.model_validate(pref)


@router.get("/studio/skills", response_model=SkillListResponse)
async def list_skills(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> SkillListResponse:
    result = await session.execute(
        select(UserSkill).where(UserSkill.user_id == current_user.id).order_by(UserSkill.trigger)
    )
    skills = result.scalars().all()
    return SkillListResponse(
        skills=[UserSkillResponse.model_validate(s) for s in skills],
        total=len(skills),
    )


@router.post("/studio/skills", response_model=UserSkillResponse, status_code=status.HTTP_201_CREATED)
async def create_skill(
    body: CreateSkillRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> UserSkillResponse:
    # Prevents concurrent requests on Database that could exceed the skill cap
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
        {"key": f"user_skill_create:{current_user.id}"},
    )

    # Enforce per-user cap
    count_result = await session.execute(
        select(func.count()).select_from(UserSkill).where(UserSkill.user_id == current_user.id)
    )
    current_count = count_result.scalar_one()
    if current_count >= _MAX_SKILLS_PER_USER:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Maximum of {_MAX_SKILLS_PER_USER} skills per user reached.",
        )

    # Duplicate trigger check
    existing = await session.execute(
        select(UserSkill).where(
            UserSkill.user_id == current_user.id,
            UserSkill.trigger == body.trigger,
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A skill with trigger '{body.trigger}' already exists.",
        )

    skill = UserSkill(
        user_id=current_user.id,
        trigger=body.trigger,
        title=body.title,
        content=body.content,
    )
    session.add(skill)
    await session.commit()
    await session.refresh(skill)
    return UserSkillResponse.model_validate(skill)


@router.patch("/studio/skills/{skill_id}", response_model=UserSkillResponse)
async def update_skill(
    skill_id: uuid.UUID,
    body: UpdateSkillRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> UserSkillResponse:
    result = await session.execute(select(UserSkill).where(UserSkill.id == skill_id))
    skill = result.scalar_one_or_none()

    if skill is None or skill.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found.")

    update_data = body.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No fields to update.",
        )

    # Duplicate trigger check when trigger is being changed
    if "trigger" in update_data and update_data["trigger"] != skill.trigger:
        existing = await session.execute(
            select(UserSkill).where(
                UserSkill.user_id == current_user.id,
                UserSkill.trigger == update_data["trigger"],
            )
        )
        if existing.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A skill with trigger '{update_data['trigger']}' already exists.",
            )

    for key, value in update_data.items():
        setattr(skill, key, value)

    session.add(skill)
    await session.commit()
    await session.refresh(skill)
    return UserSkillResponse.model_validate(skill)


@router.delete("/studio/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_skill(
    skill_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> None:
    result = await session.execute(select(UserSkill).where(UserSkill.id == skill_id))
    skill = result.scalar_one_or_none()

    if skill is None or skill.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found.")

    await session.delete(skill)
    await session.commit()
