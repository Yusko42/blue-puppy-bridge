from abc import ABC, abstractmethod
from entities.token import Token

class IVkClient(ABC):
    @abstractmethod
    def __init__(self, access_token: Token):
        pass

    @abstractmethod
    @staticmethod
    def validate_token(access_token: Token) -> bool:
        pass

    @abstractmethod
    @classmethod
    def create_validated(cls, access_token: Token) -> 'IVkClient':
        pass

    @abstractmethod
    def get_posts_from_vk(self, vk_domain: str, count: int=10) -> dict:
        pass

    @abstractmethod
    def get_video_from_vk(self, owner_id: str, video_id: str, access_key = None) -> str:
        pass

    @abstractmethod
    def get_group_name(self, group_id: str) -> str:
        pass