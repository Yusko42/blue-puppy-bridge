from domain.ports.i_settingsprovider import ISettingsProvider
from domain.entities.config.config import AppConfig

class FakeSettingsProvider(ISettingsProvider):
    def __init__(self, config: AppConfig):
        self._config = config

    def get_sync_settings(self) -> AppConfig:
        return self._config
