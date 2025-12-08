from abc import ABC, abstractmethod
from typing import List

class ITgPublisher(ABC):
    @abstractmethod
    def __init__(self, tg_client, logger):
        pass

    @abstractmethod
    def publish_post(self, channel_id, payloads) -> tuple:
        pass