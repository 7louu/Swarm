from pydantic import BaseModel
import uuid

class PublishRequest(BaseModel):
    draft_id: uuid.UUID

class PublishResponse(BaseModel):
    job_id: str
    draft_id: uuid.UUID
    status: str