from domain.tg_iface import ITgClient
from domain.entities.token import Token
from typing import Union, Dict, List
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

    async def send_text_message(self, channel_id: str, text: str):
        async with self._bot:
            await self._bot.send_message(chat_id=channel_id, text=text)

    async def send_animation_message(self, channel_id: str, animation_link: str):
        async with self._bot:
            await self._bot.send_animation(chat_id=channel_id, animation=animation_link)

    async def send_album_with_caption(self, channel_id, video_files, photo_files, audio_files, document_files, animation_files, caption: str):
        """
        video_files, photo_files — списки путей или bytes или tg_file_id
        caption — до ~1024 символов; лучше передать весь текст в caption первого элемента.
        """
        async with self._bot:
            media = []
            # Задаётся порядок файлов в альбоме: Video, Photo, Audio, Document + Caption
            for i, v_file in enumerate(video_files):
                if i == 0:
                    media.append(InputMediaVideo(media=v_file, caption=caption))
                else:
                    media.append(InputMediaVideo(media=v_file))
            for p_file in photo_files:
                media.append(InputMediaPhoto(media=p_file))
            for a_file in audio_files:
                media.append(InputMediaAudio(media=a_file))
            for d_file in document_files:
                media.append(InputMediaDocument(media=d_file))
            for an_file in animation_files:
                media.append(InputMediaAnimation(media=an_file))
            # Ограничение до 10 элементов
            media = media[:10]

            # Отправка альбома
            sent_messages = await self._bot.send_media_group(chat_id=channel_id, media=media)
            return sent_messages
        
    async def send_poll_message(self, channel_id: str, question: str, options: List[str], is_anonymous: bool):
        async with self._bot:
            option_array = []
            for op in options:
                option_array.append(InputPollOption(text=op))

            await self._bot.send_poll(chat_id=channel_id, question=question, options=option_array)