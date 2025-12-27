from domain.entities.config.config import AppConfig

from abc import ABC, abstractmethod

class ISettingsProvider(ABC):
    @abstractmethod
    def get_sync_settings(self) -> AppConfig:
        raise NotImplementedError