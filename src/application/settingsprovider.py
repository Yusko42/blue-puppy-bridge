from repositories.configrepository import ConfigRepository

class SettingsProvider:
    def __init__(self, config_repo: ConfigRepository):
        self._config_repo = config_repo
    
    def get_period(self) -> int:
        return self._config_repo.get_sync_period()
    def get_vk_token(self):
        if (self._config_repo.get_vk_token()):
            return self._config_repo.get_vk_token()
    def get_tg_token(self, channel_id: str):
        return self._config_repo.get_tg_token(channel_id)