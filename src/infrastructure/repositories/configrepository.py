from domain.entities.config import Config
from domain.entities.enum_source import Platform

from datetime import datetime

class ConfigRepository:
    def __init__(self, start_time: datetime = datetime.now()):
        self._config = Config(start_time)

    def set_sync_period(self, period: int):
        self._config.sync_period = period
    def set_start_time(self, time: datetime):
        self._config.start_time = time
    # Предполагаем, что SettingsController проверил токен на валидность и получил эти данные, а ConfigRepo просто передаёт эти данные
    def set_vk_token(self, access_token: str, channel_name: str, channel_id: str):
        self._config.set_channel(access_token, Platform.VK, channel_name, channel_id)
    def set_tg_token(self, access_token: str, channel_name: str, channel_id: str):
        self._config.set_channel(access_token, Platform.TG, channel_name, channel_id)

    def get_sync_period(self) -> int:
        return self._config.sync_period
    def get_start_time(self) -> datetime:
        return self._config.start_time
    def get_vk_token(self):
        if (self._config.vk_channel):
            return self._config.vk_channel.get_token()
    # Предполагаем, что знаем, какой id нужного нам канала
    def get_tg_token(self, channel_id: str):
        if (self._config.tg_channels[channel_id]):
            return self._config.tg_channels[channel_id].get_token()