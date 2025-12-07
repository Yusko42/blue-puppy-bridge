from domain.vk_iface import IVkClient
from abc import ABC, abstractmethod

class IVkFetcher(ABC):
    @abstractmethod
    def __init__(self, vk_client: IVkClient):
        pass

    @abstractmethod
    def fetch_posts(self, domain: str, count: int) -> list:
        pass