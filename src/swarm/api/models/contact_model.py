from typing import Optional

from pydantic import BaseModel


# the agent who sent the message
class Account(BaseModel):
    id: int
    name: str


class Sender(BaseModel):
    account: Optional[Account] = None
    additional_attributes: Optional[dict] = None
    avatar: Optional[str] = None
    custom_attributes: Optional[dict] = None
    email: Optional[str] = None
    id: int
    identifier: Optional[str] = None
    name: Optional[str] = None
    phone_number: Optional[str] = None
    thumbnail: Optional[str] = None
    blocked: Optional[bool] = None
    type: Optional[str] = None


# the user who sent the message
class Assignee(BaseModel):
    id: int
    name: str
    available_name: Optional[str] = None
    avatar_url: Optional[str] = None
    type: Optional[str] = None
    availability_status: Optional[str] = None
    thumbnail: Optional[str] = None
