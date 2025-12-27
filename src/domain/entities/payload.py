from domain.entities.enum_source import TgMediaType
from .text import TextEntity

from dataclasses import dataclass, field
from typing import List, Optional
from .attachment import Attachment

@dataclass
class Poll:
    question: str
    options: List[str]
    is_anonymous: bool
    allows_multiple_answers: bool

""" DTO поста: для отправки в Telegram """
@dataclass
class Payload:
    media_type: TgMediaType                                     # Type of attachments (media_album, doc, poll, etc.)
    text: str = ""                                              # Text from the post
    entities: List[TextEntity]  = field(default_factory=list)   # List of entities (such as links in text)  
    media_group: List[Attachment] = field(default_factory=list) # List of attachments
    poll: Optional[Poll] = None

    def is_empty(self) -> bool:
        return (
            not self.text and 
            not self.media_group and 
            not self.poll
        )