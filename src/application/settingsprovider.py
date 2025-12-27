from domain.ports.repositories.i_configrepository import IConfigRepository
from domain.ports.i_settingsprovider import ISettingsProvider
from domain.entities.config.config import AppConfig

class SettingsProvider (ISettingsProvider):
    def __init__(self, cfg_repo: IConfigRepository):
        self._repo = cfg_repo
    def get_sync_settings(self) -> AppConfig:
        return self._repo.load()