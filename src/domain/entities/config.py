from dataclasses import dataclass
from enum_source import Platform
from channel import Channel
from typing import Dict, Optional
from datetime import datetime

# TODO: весь config; связь с БД, обмен данными, доступ к соотв-м объектам, шифровка??
class Config:
    def __init__(self, start_time: datetime):
        self.sync_period: int = 60 # Default value
        self.start_time: datetime = start_time # NOTE: default значение берется на старте программы, НО ЕСЛИ ЗНАЧЕНИЕ ГДЕ-ТО СОХРАНЕНО, ТО ПОДТЯГИВАЕТСЯ ОТТУДА 
        self.vk_channel: Optional[Channel] = None
        self.tg_channels: Dict[str, Channel]

    # Нужно сначала получить ИМЯ, ИСТОЧНИК и ID КАНАЛА, чтобы вписывать в Channel. 
    # Предполагаем, что SettingsController проверил токен на валидность и получил эти данные, а ConfigRepo просто передаёт эти данные
    def set_channel(self, access_token: str, source: Platform, channel_name: str, channel_id: str):
        if source == Platform.VK:
            self.vk_channel = Channel(access_token, source, channel_name, channel_id)
        elif source == Platform.TG:
            self.tg_channels[channel_id] = Channel(access_token, source, channel_name, channel_id)
    

    # 1. Где будут храниться - в бд или здесь
    # 2. Методы для доступа к частоте и каналам - чтобы оттуда их доставать/изменять. Отдать ConfigRepo, а Config сделать dataclass?

    # 1. Смотри: это domain objects, у которых есть методы для управления ими. Данные можно сохранять в JSON файлах для простоты.
    # 2. Так если это entity, ему не надо методов лол