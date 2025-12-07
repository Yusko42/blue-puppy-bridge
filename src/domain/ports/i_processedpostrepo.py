from domain.entities.processedpost import ProcessedPost
from domain.entities.enum_source import Status, ChannelResultStatus

from abc import ABC, abstractmethod

class IProcessedPostRepository(ABC):
    @abstractmethod
    def __init__(self, session_factory):
        pass

    @abstractmethod
    def insert_if_not_exists(self, post_id: str, payload_hash: str | None = None) -> bool:
        pass

    @abstractmethod
    def save(self, pp: ProcessedPost):
        pass

    @abstractmethod
    def load(self, post_id: str) -> ProcessedPost | None:
        pass

    @abstractmethod
    def mark_channel_result(self, post_id: str, chat_id: str,
        status: ChannelResultStatus,
        msg_id=None, error=None):
        pass