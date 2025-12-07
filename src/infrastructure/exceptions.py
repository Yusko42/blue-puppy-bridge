"""VK Client Exceptions"""

class VkApiException(Exception):
    """Базовое исключение для VK API"""
    pass

class VkApiError(VkApiException):
    """Ошибка API VK (error в ответе)"""
    def __init__(self, code: int, message: str):
        self.code = code
        self.message = message
        super().__init__(f"VK API Error {code}: {message}")

class VkConnectionError(VkApiException):
    """Ошибка соединения"""
    pass

class VkResponseError(VkApiException):
    """Ошибка парсинга ответа"""
    pass


"""TG Client Exceptions"""
class TgApiException(Exception):
    """Базовое исключение для TG API"""
    pass

class TgApiError(TgApiException):
    """Ошибка API VK (error в ответе)"""
    def __init__(self, code: int, message: str):
        self.code = code
        self.message = message
        super().__init__(f"VK API Error {code}: {message}")

class TgConnectionError(TgApiException):
    """Ошибка соединения"""
    pass

class TgResponseError(TgApiException):
    """Ошибка парсинга ответа"""
    pass