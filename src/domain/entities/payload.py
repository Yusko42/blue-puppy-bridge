from dataclasses import dataclass, field
from typing import List, Optional
from attachment import Attachment

@dataclass
class Poll:
    question: str
    options: List[str]
    is_anonymous: bool
    allows_multiple_answers: bool

""" DTO поста: для отправки в Telegram """
@dataclass
class Payload:
    text: str = ""                                  # Text from the post
    entities: list  = field(default_factory=list)   # List of entities (such as links in text)  
    media_group: Optional[List[Attachment]] = None  # List of attachments
    #media_type: str = ""                            # Type of attachments (photo, video, etc)
    poll: Optional[Poll] = None

    def is_empty(self) -> bool:
        return (
            not self.text and 
            not self.media_group and 
            not self.poll
        )