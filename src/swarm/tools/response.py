from dataclasses import dataclass as data_class
from typing import Any, Dict, Optional


@data_class
class ToolResponse:
    success: bool
    data: Dict[str, Any]
    metadata: Dict[str, Any]
    error: Optional[str] = None
    has_more: bool = False
