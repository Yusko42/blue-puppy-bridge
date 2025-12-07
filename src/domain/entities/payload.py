from dataclasses import dataclass
from typing import List, Optional
from attachment import Attachment

""" DTO поста: для отправки в Telegram """
@dataclass
class Payload:
    text: str                   # Text from the post
    entities: list              # List of entities (such as links in text)  
    media_group: Optional[List] = None  
    attachment: Optional[List] = None  # List of attachments

    def is_empty(self) -> bool:
        return not self.text and not self.media_group