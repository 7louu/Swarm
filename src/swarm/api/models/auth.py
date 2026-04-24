import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from swarm.database.models.user import AuthProvider, PrimaryUseCase, UserRole


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: Optional[str] = None
    role: UserRole = UserRole.USER


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: Optional[str] = None


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    display_name: Optional[str] = None
    role: UserRole
    is_active: bool
    avatar_seed: str
    avatar_style: str
    primary_use_case: Optional[PrimaryUseCase] = None
    onboarding_completed: bool
    onboarding_version: int
    auth_provider: AuthProvider
    google_linked: bool
    email_verified: bool
    created_at: datetime
    updated_at: datetime
    last_seen_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class AuthProvidersResponse(BaseModel):
    google_enabled: bool
    email_verification_required: bool


class UpdateProfileRequest(BaseModel):
    display_name: Optional[str] = Field(default=None, max_length=120)
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)
    avatar_seed: Optional[str] = Field(default=None, max_length=64)
    avatar_style: Optional[str] = Field(default=None, max_length=32)
    primary_use_case: Optional[PrimaryUseCase] = None
    onboarding_completed: Optional[bool] = None


class ResendVerificationRequest(BaseModel):
    email: EmailStr
