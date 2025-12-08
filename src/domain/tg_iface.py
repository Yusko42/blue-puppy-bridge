# Ограничение на кол-во TG-каналов - не более 5 штук!
# Для файлов вообще достаточно просто ссылок. А вот для опросов... Тут нужен парсер -> отдельный метод

from abc import ABC, abstractmethod

class ITgClient(ABC):
    @abstractmethod
    def __init__(self):
        pass

    # Валидация токена
    @abstractmethod
    @staticmethod
    def validate_token(access_token) -> bool:
        pass

    @abstractmethod
    async def send_text_message(self, channel_id, text, entities) -> bool:
        pass

    @abstractmethod
    async def send_photo(self, channel_id, photo_url, caption, entities) -> bool:
        pass

    @abstractmethod
    async def send_video(self, channel_id, video_url, caption, entities) -> bool:
        pass

    @abstractmethod
    async def send_document(self, channel_id, document_url, caption, entities) -> bool:
        pass

    @abstractmethod
    async def send_animation_message(self, channel_id, animation_link, caption, entities) -> bool:
        pass

    @abstractmethod
    async def send_album_with_caption(self, channel_id, video_files, photo_files, document_files, animation_files, caption, entities) -> bool:
        pass

    @abstractmethod
    async def send_poll_message(self, channel_id, question, options, is_anonymous, multiple) -> bool:
        pass