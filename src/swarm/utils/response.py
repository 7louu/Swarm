from pydantic import BaseModel
from datetime import datetime

class ModelResponse(BaseModel):
    content: str
    model_name: str
    generation_time_seconds: float
    input_tokens: int
    output_tokens: int
    finish_reason: str
    created_at: datetime