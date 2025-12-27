from domain.entities.payload import Payload
from domain.entities.processedpost import PayloadResult

from abc import ABC, abstractmethod
from typing import List

class ITgPublisher(ABC):
    @abstractmethod
    def publish_post(self, channel_id: str, payloads: List[Payload], vk_post_id: str) -> List[PayloadResult]:
        """Публикует все payload в один канал; возвращает список PayloadResult (по одному на payload_index)"""
        raise NotImplementedError