from .textsplitter import VkTextParser, TextSplitter, TextIterator
from domain.entities.post import Post
from domain.entities.payload import Payload, Poll
from domain.entities.enum_source import TgMediaType, AttachmentType
from domain.entities.attachment import Attachment
from domain.ports.i_logrecorder import ILogRecorder

from typing import List, Dict, Optional

#import logger # TODO: подставить своё решение! Через __init__?

class PostProcessor:
    MAX_PER_GROUP = 10

    def __init__(self, logger: Optional[ILogRecorder] = None):
        self.parser = VkTextParser()
        self.splitter = TextSplitter()
        self.logger = logger

    """ Разбиваем пост на сообщения, если необходимо. Возвращаем List[Payload] """    
    def process_post(self, post: Post) -> List['Payload']:
        clean_text, entities = self.parser.parse_vk_text(post.text)    
        media_groups = self._group_media_by_type(post.attachments)
    
        payloads = []

        has_any_media = any(len(media_list) > 0 for media_list in media_groups.values())

        # Разделяем текст на чанки в рамках итератора, затем раздаём по одному чанку на Payload
        text_iterator = TextIterator(clean_text, entities, has_media=has_any_media)

        # 1: Есть фото / видео  
        if 'photo' in media_groups or 'video' in media_groups:
            photos = media_groups.get('photo', [])
            videos = media_groups.get('video', [])
            if photos or videos:
                payloads.extend(self._process_mixed_media(text_iterator, photos, videos))
                media_groups.pop('photo', None)
                media_groups.pop('video', None)
        
        # 2: Остальные типы медиа (документы, ссылки, опросы, gif-анимации)
        # Каждый Payload с таким медиа получает по куску текста
        payloads.extend(self._process_other_media(text_iterator, media_groups))
        
        # 3: Только текст (без медиа)
        if not payloads and clean_text:
            payloads.extend(self._process_text_only(text_iterator))
        
        return payloads
    
    def _group_media_by_type(self, attachments: List[Attachment]) -> Dict[str, List[Attachment]]:
        groups = {
            'photo': [],
            'video': [],
            'doc': [],
            'poll': [],
            #'link': []
        }
        
        for attachment in attachments:
            key = attachment.type.value
            if key in groups:
                groups[key].append(attachment)
        
        return groups
    
    def _process_mixed_media(self, text_iterator: TextIterator, photos, videos) -> List['Payload']:
        payloads = []
        MAX_PER_GROUP = 10

        media_groups = self._group_media_for_albums(photos, videos)

        # Создаём Payload для каждой групппы из 10 элементов
        for media_group in media_groups:
            if text_iterator.has_next():
                chunk = text_iterator.get_next()
                if chunk:
                    text = chunk.text
                    entities = chunk.entities
                else:
                    text = ""
                    entities = []
            
            # Помечаем тип Payload как media_album (сочетает в себе video + audio)
            payload = Payload(
                media_type=TgMediaType.MEDIA_ALBUM,
                text=text,
                entities=entities,
                media_group=media_group
            )
            payloads.append(payload)

        return payloads
    
    def _group_media_for_albums(self, photos: List, videos: List) -> List[List]:
        """
        Группирует медиа в альбомы по правилам Telegram:
        - В одном альбоме фото или видео
        - Максимум 10 элементов в альбоме
        В порядке идут сначала видео, затем - фото
        """
        media_list = videos + photos
        albums = []
        
        if media_list:
            for i in range(0, len(media_list), self.MAX_PER_GROUP):
                album = media_list[i:i+self.MAX_PER_GROUP]
                albums.append(album)
        
        return albums
    
    def _process_other_media(self, text_iterator: TextIterator, 
                            media_groups: Dict[str, List[Attachment]]) -> List[Payload]:
        """Обработка документов, ссылок, опросов"""
        payloads: List[Payload] = []
        
        for media_type, media_list in media_groups.items():
            for media in media_list:
                # Обработка ссылки: добавляем её в последний payload
                #if media_type == 'link':
                #    if media.meta: 
                #        url = media.meta.get("url")
                #        last_payload = payloads[len(payloads)-1].media_group
                #        if url and last_payload:
                #            last_payload.append(
                #                Attachment(
                #                    type=AttachmentType.LINK,
                #                    url=url
                #                )
                #            )
                # Обработка опроса отдельно
                if media_type == 'poll':
                    poll_payload = self._create_poll_payload(media)
                    if poll_payload:
                        payloads.append(poll_payload)
                    continue

                # Если не опрос, получаем чанк текста, либо пустой, если закончились
                if text_iterator.has_next():
                    chunk = text_iterator.get_next()
                    if chunk:
                        text = chunk.text
                        entities = chunk.entities
                    else:
                        text = ""
                        entities = []
                
                # Определяем анимацию по типу файла и его размеру
                is_gif = self._is_gif_attachment(media)

                payload = Payload(
                    text=text,
                    entities=entities,
                    media_group=[media],
                    media_type=TgMediaType.ANIMATION if is_gif else TgMediaType.DOC
                )
                payloads.append(payload)
        
        return payloads
    
    def _is_gif_attachment(self, media: Attachment) -> bool:
        if not media.meta:
            return False
        
        # Проверяем по расширению и размеру
        ext = media.meta.get("ext")
        size = media.meta.get("size")
        
        return (ext == "gif" and size is not None and 
                isinstance(size, (int, str)) and int(size) < 50000000)  # 50MB - лимит Telegram
    
    def _is_link_attachment(self, media: Attachment) -> bool:
        return True if media.type == AttachmentType.LINK else False

    
    def _create_poll_payload(self, media: Attachment) -> Optional[Payload]:
        meta = media.meta
        if not meta:
            return None

        question = meta.get("question")
        options_raw = meta.get("answers")
        is_anonymous = meta.get('anonymous', False) 
        allows_multiple_answers = meta.get('multiple', False)
        
        options = []

        if question is None or options_raw is None:
            return None

        for op in options_raw:
            option_text = op.get('text')
            if option_text is None:
                return None
            options.append(option_text)

        # Проверяем количество опций (Telegram: 2-10)
        if len(options) < 2 or len(options) > 10:
            if self.logger:
                self.logger.warning(f"Poll has invalid options count: {len(options)}")
            return None
        
        # Проверяем длину вопроса (Telegram: max 300 символов)
        if len(question) > 300:
            if self.logger:
                self.logger.warning(f"Poll question is too long: {len(question)} chars")
            question = question[:297] + "..."

        payload = Payload(
            poll = Poll(
                question=question,
                options=options,
                is_anonymous=bool(is_anonymous),
                allows_multiple_answers=bool(allows_multiple_answers)
            ),
            media_type=TgMediaType.POLL
        )
        return payload

    def _process_text_only(self, text_iterator: TextIterator) -> List[Payload]:
        payloads = []
        while text_iterator.has_next():
            chunk = text_iterator.get_next()
            if chunk:
                text = chunk.text
                entities = chunk.entities
            else:
                text = ""
                entities = []
        
            payloads.append(Payload(
                text=text,
                entities=entities,
                media_type=TgMediaType.TEXT
            ))
        
        return payloads