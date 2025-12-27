# Ограничение на кол-во TG-каналов - не более 5 штук!
# Для файлов вообще достаточно просто ссылок. А вот для опросов... Тут нужен парсер -> отдельный метод
from domain.ports.i_logrecorder import ILogRecorder
from typing import Optional

from abc import ABC, abstractmethod

class ITgClient(ABC):
    @abstractmethod
    def validate_token(access_token) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def create(cls, token: str, logger: Optional[ILogRecorder] = None):
        raise NotImplementedError

    @abstractmethod
    async def send_text_message(self, channel_id, text, entities):
        raise NotImplementedError

    @abstractmethod
    async def send_photo(self, channel_id, photo_url, caption, entities):
        raise NotImplementedError

    @abstractmethod
    async def send_video(self, channel_id, video_url, caption, entities):
        raise NotImplementedError

    @abstractmethod
    async def send_document(self, channel_id, document_url, caption, entities):
        raise NotImplementedError

    @abstractmethod
    async def send_animation_message(self, channel_id, animation_link, caption, entities):
        raise NotImplementedError

    @abstractmethod
    async def send_album_with_caption(self, channel_id, video_files, photo_files, document_files, animation_files, caption, entities):
        raise NotImplementedError

    @abstractmethod
    async def send_poll_message(self, channel_id, question, options, is_anonymous, multiple):
        raise NotImplementedError