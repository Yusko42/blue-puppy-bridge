from domain.ports.i_logrecorder import ILogRecorder
from ...entities.token import Token

from abc import ABC, abstractmethod
from typing import Optional

class IVkClient(ABC):
    @abstractmethod
    def validate_token(access_tokenn) -> bool:
        raise NotImplementedError

    @abstractmethod
    def create_validated(cls, access_token: Token, logger: Optional[ILogRecorder] = None) -> 'IVkClient':
        raise NotImplementedError

    @abstractmethod
    def get_posts_from_vk(self, vk_domain: str, count: int=10) -> dict:
        raise NotImplementedError

    @abstractmethod
    def get_video_from_vk(self, owner_id: str, video_id: str, access_key = None) -> str:
        raise NotImplementedError

    @abstractmethod
    def get_group_name(self, group_id: str) -> str:
        raise NotImplementedError