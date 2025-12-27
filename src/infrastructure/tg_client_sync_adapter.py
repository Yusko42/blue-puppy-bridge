import asyncio
from typing import Optional, List, Any
from domain.ports.clients.tg_iface import ITgClient  # интерфейс
from domain.ports.i_logrecorder import ILogRecorder
from .tg_client import TgClient  # async-клиент

from telegram import Bot
from telegram.error import TelegramError 

class TgClientSyncAdapterSimple(ITgClient):
    def __init__(self, token: str, logger=None):
        # создаём асинхронный клиент при первом вызове
        self._token = token
        self._logger = logger
        self._async_client = asyncio.run(TgClient.create(token))

    @staticmethod
    def validate_token(token: str) -> bool:
        try:
            return TgClient.validate_token(token)
        except Exception:
            return False

    @classmethod
    async def create(cls, token: str, logger: Optional[ILogRecorder] = None):
        raise NotImplementedError

    def _ensure_client(self):
        if self._async_client is None:
            # TgClient.create — async classmethod, используем asyncio.run
            self._async_client = asyncio.run(TgClient.create(self._token, logger=self._logger))

    def send_text_message(self, channel_id: str, text: str, entities: Optional[List[Any]] = None):
        self._ensure_client()
        if self._async_client:
            return asyncio.run(self._async_client.send_text_message(channel_id, text, entities))

    def send_photo(self, channel_id: str, photo_url: str, caption: str, entities: Optional[List[Any]] = None):
        self._ensure_client()
        if self._async_client:
            return asyncio.run(self._async_client.send_photo(channel_id, photo_url, caption, entities))

    def send_video(self, channel_id: str, video_url: str, caption: str, entities: Optional[List[Any]] = None):
        self._ensure_client()
        if self._async_client:
            return asyncio.run(self._async_client.send_video(channel_id, video_url, caption, entities))

    def send_document(self, channel_id: str, document_url: str, caption: str, entities: Optional[List[Any]] = None):
        self._ensure_client()
        if self._async_client:
            return asyncio.run(self._async_client.send_document(channel_id, document_url, caption, entities))

    def send_animation_message(self, channel_id: str, animation_link: str, caption: str, entities: Optional[List[Any]] = None):
        self._ensure_client()
        if self._async_client:
            return asyncio.run(self._async_client.send_animation_message(channel_id, animation_link, caption, entities))

    def send_album_with_caption(self, channel_id: str, video_files, photo_files, document_files, animation_files, caption: str, entities: Optional[List[Any]] = None):
        self._ensure_client()
        if self._async_client:
            return asyncio.run(self._async_client.send_album_with_caption(channel_id, video_files, photo_files, document_files, animation_files, caption, entities))

    def send_poll_message(self, channel_id: str, question: str, options: List[str], is_anonymous: bool, multiple: bool):
        self._ensure_client()
        if self._async_client:
            return asyncio.run(self._async_client.send_poll_message(channel_id, question, options, is_anonymous, multiple))
