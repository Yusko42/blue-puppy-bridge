from domain.tg_iface import ITgClient
from domain.entities.token import Token
from typing import Union, Dict, List, Optional
import asyncio
from telegram import Bot, InputMediaVideo, InputMediaPhoto, InputMediaAudio, InputMediaDocument, InputMediaAnimation, InputPollOption
from telegram.error import TelegramError 

CHANNEL_MAX_NUMBER = 10

# Текст в одном сообщении УЖЕ должен быть поделён на правильный формат (4096 без медиа, 1024 с медиа)!

class TgClient(ITgClient):
    def __init__(self, token: Token):
        self._bot: Bot = Bot(token=token.get_token())
        self._channels: List[str] = []

    @staticmethod
    async def validate_token(access_token: Token) -> bool:
        try:
            bot = Bot(token=access_token.get_token())
            async with bot:
                await bot.get_me()
            return True
        except TelegramError:
            return False
        
    @classmethod
    async def create(cls, token: Token):
        if not await TgClient.validate_token(token):
            raise ValueError("Invalid TG token")
        return TgClient(token)

    def add_channel(self, channel_id: str):
        self._channels.append(channel_id)
    
    def get_channels(self) -> List[str]:
        return list(self._channels)

    async def send_text_message(self, channel_id: str, text: str, entities: Optional[List] = None) -> bool:
        async with self._bot:
            message = await self._bot.send_message(chat_id=channel_id, text=text, entities=entities)
            if message:
                return True
        return False
    
    async def send_photo(self, channel_id: str, photo_url: str, caption: str, entities: Optional[List] = None) -> bool:
        async with self._bot:
            message = await self._bot.send_photo(chat_id=channel_id, photo=photo_url, caption=caption, caption_entities=entities)
            if message:
                return True
        return False
    async def send_video(self, channel_id: str, video_url: str, caption: str, entities: Optional[List] = None) -> bool:
        async with self._bot:
            message = await self._bot.send_video(chat_id=channel_id, video=video_url, caption=caption, caption_entities=entities)    
            if message:
                return True
        return False
    
    async def send_document(self, channel_id: str, document_url: str, caption: str, entities: Optional[List] = None) -> bool:
        async with self._bot:
            message = await self._bot.send_document(chat_id=channel_id, document=document_url, caption=caption, caption_entities=entities)
            if message:
                return True
        return False
    
    async def send_animation_message(self, channel_id: str, animation_link: str, caption: str, entities: Optional[List] = None) -> bool:
        async with self._bot:
            message = await self._bot.send_animation(chat_id=channel_id, animation=animation_link, caption=caption, caption_entities=entities)
            if message:
                return True
        return False

    async def send_album_with_caption(self, channel_id, video_files, photo_files, 
                                      document_files, animation_files, 
                                      caption: str, entities: Optional[List] = None) -> bool:
        """
        video_files, photo_files — списки путей или bytes или url
        caption — до ~1024 символов; лучше передать весь текст в caption первого элемента.
        """
        async with self._bot:
            media = []
            # Задаётся порядок файлов в альбоме: Video, Photo, Document + Caption
            for i, v_file in enumerate(video_files):
                if i == 0:
                    media.append(InputMediaVideo(media=v_file, caption=caption, caption_entities=entities))
                else:
                    media.append(InputMediaVideo(media=v_file))
            for p_file in photo_files:
                media.append(InputMediaPhoto(media=p_file))
            for d_file in document_files:
                media.append(InputMediaDocument(media=d_file))
            for an_file in animation_files:
                media.append(InputMediaAnimation(media=an_file))
            # Ограничение до 10 элементов
            media = media[:10]

            # Отправка альбома
            sent_messages = await self._bot.send_media_group(chat_id=channel_id, media=media)
            if sent_messages:
                return True
        return False
        
    async def send_poll_message(self, channel_id: str, question: str, options: List[str], is_anonymous: bool, multiple: bool):
        async with self._bot:
            option_array = []
            for op in options:
                option_array.append(InputPollOption(text=op))

            await self._bot.send_poll(chat_id=channel_id, question=question, options=option_array, is_anonymous=is_anonymous, allows_multiple_answers=multiple)