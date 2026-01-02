import asyncio, inspect

from domain.entities.config.config import AppConfig, VkConfig, TgConfig, TgChannelConfig
from infrastructure.repositories.configrepository import ConfigRepository
from infrastructure.tg_client_sync_adapter import TgClient
from infrastructure.tg_client_sync_adapter import TgClientSyncAdapterSimple
from infrastructure.vk_client import VkClient

from domain.entities.token import Token

# TODO: шифровать передаваемые токены либо подтягивать/загружать в окружение для безопасности

class SettingsController:
    def __init__(self, cfg_repo: ConfigRepository):
        self._repo = cfg_repo

    def load(self) -> AppConfig:
        return self._repo.load()

    def save(self, cfg: AppConfig):
        self._repo.save(cfg)

    def update_vk(self, token: str, group_id: str):
        cfg = self._repo.load()
        cfg.vk = VkConfig(admin_token=Token(token), group_id=group_id)
        self._repo.save(cfg)

    def update_tg(self, bot_token: str, channels: list[tuple[str, str]]):
        # channels: list of (id, name)
        cfg = self._repo.load()
        ch_objs = [TgChannelConfig(channel_id=c[0], name=c[1]) for c in channels]
        cfg.telegram = TgConfig(bot_token=Token(bot_token), channels=ch_objs)
        self._repo.save(cfg)

    def update_sync_period(self, seconds: int):
        cfg = self._repo.load()
        cfg.sync_period = int(seconds)
        self._repo.save(cfg)

    def validate_tokens(self) -> tuple[bool, str]:
        cfg = self._repo.load()
        # VK token
        if cfg.vk and cfg.vk.admin_token:
            try:
                ok = VkClient.validate_token(cfg.vk.admin_token.id)
            except Exception as e:
                return False, f"VK token validation error: {e}"
            if not ok:
                return False, "VK token invalid"

        # TG token — use sync method on adapter (must be implemented)
        if cfg.telegram and cfg.telegram.bot_token:
            try:
                ok = TgClientSyncAdapterSimple.validate_token(cfg.telegram.bot_token.id)
            except Exception as e:
                return False, f"TG token validation error: {e}"
            if not ok:
                return False, "TG token invalid"

        return True, "OK"

    def validate_tokens_old(self) -> tuple[bool, str]:
        """
        Проверяет токены через VkClient/TgClient.
        Возвращает (ok, message).
        """
        cfg = self._repo.load()
        if not cfg.vk or not cfg.vk.admin_token:
            return False, "VK token missing"
        if not cfg.telegram or not cfg.telegram.bot_token:
            return False, "TG token missing"

        # здесь используем статические/заглушечные методы валидаторов
        # в реальности заменим на VkClient.validate_token и TgClient.validate_token
        vk_ok = VkClient.validate_token(cfg.vk.admin_token.id)
        if not vk_ok:
            return False, "VK token invalid"

        if inspect.iscoroutinefunction(TgClient.validate_token):
            tg_ok = asyncio.run(TgClient.validate_token(cfg.telegram.bot_token.id))
        else:
            tg_ok = TgClient.validate_token(cfg.telegram.bot_token.id)
        if not tg_ok:
            return False, "TG token invalid"

        return True, "Tokens valid"
