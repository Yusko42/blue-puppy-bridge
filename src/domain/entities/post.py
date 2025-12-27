from dataclasses import dataclass, field
from typing import List
from .attachment import Attachment
from datetime import datetime

""" DTO поста: изначальное представление поста из VK """
@dataclass(frozen=True)
class Post:
    post_id: str                    # Post's ID
    vk_group_id: str                # ID of VK community
    created_at: datetime            # Time of posting
    text: str                       # Text from the post
    attachments: List[Attachment] = field(default_factory=list)

    def has_media(self) -> bool:
        return len(self.attachments) > 0