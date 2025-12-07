# Ограничение на кол-во TG-каналов - не более 5 штук!
# Для файлов вообще достаточно просто ссылок. А вот для опросов... Тут нужен парсер -> отдельный метод

from abc import ABC, abstractmethod

class ITgClient(ABC):
    def __init__(self):
        pass

    # Валидация токена
    @abstractmethod
    def validate_token() -> bool:
        pass

    @abstractmethod
    def send_text_message():
        pass

    @abstractmethod
    def send_animation_message():
        pass

    @abstractmethod
    def send_album_with_caption():
        pass