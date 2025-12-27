from abc import ABC, abstractmethod
from typing import Any

class ILogRecorder(ABC):
    @abstractmethod
    def info(self, msg: str, **context: Any) -> None:
        """Structured info-level log."""
        raise NotImplementedError

    @abstractmethod
    def warning(self, msg: str, **context: Any) -> None:
        raise NotImplementedError

    @abstractmethod
    def error(self, msg: str, **context: Any) -> None:
        raise NotImplementedError

    @abstractmethod
    def exception(self, msg: str, **context: Any) -> None:
        """Log exception with traceback."""
        raise NotImplementedError

    @abstractmethod
    def debug(self, msg: str, **context: Any) -> None:
        raise NotImplementedError