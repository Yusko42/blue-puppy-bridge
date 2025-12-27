from abc import ABC, abstractmethod
from typing import Optional, Mapping, Any

class INotificationService(ABC):
    @abstractmethod
    def notify_info(self, title: str, message: str, metadata: Optional[Mapping[str, Any]] = None) -> None:
        raise NotImplementedError

    @abstractmethod
    def notify_error(self, title: str, message: str, metadata: Optional[Mapping[str, Any]] = None) -> None:
        raise NotImplementedError
