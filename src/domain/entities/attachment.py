from typing import Dict, Any, Optional
from dataclasses import dataclass
from .enum_source import AttachmentType

@dataclass
class Attachment:
    type: AttachmentType
    url: Optional[str] = None
    meta: Optional[Dict[str, Any]] = None