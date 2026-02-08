from typing import Any, Dict, Optional
from dataclasses import dataclass as data_class

@data_class
class ToolResponse:
    success: bool
    data: Dict[str, Any]
    metadata: Dict[str, Any]
    error: Optional[str] = None