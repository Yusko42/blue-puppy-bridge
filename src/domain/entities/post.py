from dataclasses import dataclass
from typing import List
from attachment import Attachment
from datetime import datetime

""" DTO поста: изначальное представление поста из VK """
@dataclass
class Post:
    post_id: str                    # Post's ID
    vk_group_id: str                # ID of VK community
    created_at: datetime            
    text: str                       # Text from the post
    attachments: List[Attachment]   # List of attachments

    def has_media(self) -> bool:
        return len(self.attachments) > 0