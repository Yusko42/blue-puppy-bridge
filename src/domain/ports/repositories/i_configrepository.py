from domain.entities.config.config import AppConfig
from abc import ABC, abstractmethod

class IConfigRepository(ABC):
    @abstractmethod
    def load(self) -> AppConfig:
        raise NotImplementedError

    @abstractmethod
    def save(self, config: AppConfig) -> None:
        raise NotImplementedError