from domain.entities.processedpost import ProcessedPost
from domain.entities.enum_source import Status, ChannelResultStatus

from typing import Optional
from abc import ABC, abstractmethod

class IProcessedPostRepository(ABC):
    @abstractmethod
    def insert_if_not_exists(self, post_id: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def save(self, pp: ProcessedPost):
        raise NotImplementedError

    @abstractmethod
    def load(self, post_id: str) -> Optional[ProcessedPost]:
        raise NotImplementedError

    @abstractmethod
    def mark_channel_result(self, post_id: str, chat_id: str, 
        status: ChannelResultStatus, msg_id: Optional[str], 
        error: Optional[str]):
        raise NotImplementedError