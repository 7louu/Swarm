from datetime import datetime
from typing import Any

from pydantic import BaseModel


class ModelResponse(BaseModel):
    content: str
    model_name: str
    generation_time_seconds: float
    input_tokens: int
    output_tokens: int
    finish_reason: str
    created_at: datetime
    tool_calls: list[dict[str, Any]] = []
