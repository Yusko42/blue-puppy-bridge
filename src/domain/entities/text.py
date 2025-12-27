from dataclasses import dataclass
from typing import List, Optional

@dataclass
class TextEntity:
    type: str
    offset: int
    length: int
    url: Optional[str] = None  # Только для text_link

@dataclass
class TextChunk:
    text: str
    entities: List[TextEntity]
    is_last_chunk: bool = False