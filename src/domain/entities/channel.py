from enum_source import Platform
from typing import Optional
from .token import Token

class Channel:
    def __init__(self, token_id: str, source: Platform, name: str, channel_id: str):
        self.__token: Token = Token(token_id)
        self.__source: Platform = source
        self.__name: str = name
        self.__channel_id: str = channel_id

    def get_token(self) -> str:
        return self.__token.get_token()

    def get_name(self) -> str:
        return self.__name
    
    def get_source(self) -> Platform:
        return self.__source

    def get_channel_id(self) -> str:
        return self.__channel_id
