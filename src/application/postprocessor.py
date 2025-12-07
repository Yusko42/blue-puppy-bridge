from domain.entities.post import Post
from domain.entities.payload import Payload
from textsplitter import VkTextParser, TextSplitter, TextEntity
from domain.entities.attachment import Attachment

from typing import List, Dict

class PostProcessor:
    def __init__(self):
        self.parser = VkTextParser()
        self.splitter = TextSplitter()

    """ Разбиваем пост на сообщения, если необходимо. Возвращаем List[Payload] """    
    def process_post(self, post: Post) -> List['Payload']:
        clean_text, entities = self.parser.parse_vk_text(post.text)    
        media_groups = self._group_media_by_type(post.attachments)
    
        payloads = []
        
        # 1: Есть видео (отправляем отдельно)
        if 'video' in media_groups and media_groups['video']:
            payloads.extend(self._create_video_payloads(clean_text, entities, media_groups['video']))
            del media_groups['video']
        
        # 2: Есть фото
        if 'photo' in media_groups and media_groups['photo']:
            for i in range(0, len(media_groups['photo']), 10):
                photo_group = media_groups['photo'][i:i+10]
                
                attached_text = clean_text if i == 0 else ""
                attached_entities = entities if i == 0 else []
                
                text_chunks = self.splitter.split_text(attached_text, attached_entities, has_media=True)
                
                # Создаём payload для каждой части текста
                for j, chunk in enumerate(text_chunks):
                    is_last = (j == len(text_chunks) - 1)
                    
                    payload = Payload(
                        text=chunk.text,
                        entities=chunk.entities,
                        media_group=photo_group if is_last else [],
                    )
                    payloads.append(payload)
            
            del media_groups['photo']
        
        # 3: Остальные типы медиа (документы, ссылки и т.д.)
        for media_type, media_list in media_groups.items():
            for media in media_list:
                text_chunks = self.splitter.split_text(clean_text, entities, has_media=True)
                
                for chunk in text_chunks:
                    payload = Payload(
                        text=chunk.text,
                        entities=chunk.entities,
                        attachment=media,
                    )
                    payloads.append(payload)
        
        # 4: Только текст (без медиа)
        if not payloads and clean_text:
            text_chunks = self.splitter.split_text(clean_text, entities, has_media=False)
            
            for chunk in text_chunks:
                payload = Payload(
                    text=chunk.text,
                    entities=chunk.entities,
                )
                payloads.append(payload)
        
        return payloads
    
    def _group_media_by_type(self, attachments: List[Attachment]) -> Dict[str, List]:
        groups = {
            'photo': [],
            'video': [],
            'doc': [],
            'poll': [],
            'link': []
        }
        
        for attachment in attachments:
            if attachment.type in groups:
                groups[attachment.type.value].append(attachment)
        
        return groups
    
    def _create_video_payloads(self, text: str, entities: List[TextEntity], videos: List) -> List['Payload']:
        """Создаёт payload для видео (каждое видео - отдельный пост)"""
        payloads = []
        MAX_VIDEOS_PER_GROUP = 10

        for i in range(0, len(videos), MAX_VIDEOS_PER_GROUP):
            video_group = videos[i:i + MAX_VIDEOS_PER_GROUP]
            attached_text = text if i == 0 else ""
            attached_entities = entities if i == 0 else []

            text_chunks = self.splitter.split_text(attached_text, attached_entities, has_media=True)

            # Создаём один Payload для всей группы видео
            for chunk in text_chunks:
                payload = Payload(
                    text=chunk.text,
                    entities=chunk.entities,
                    media_group=video_group
                )
                payloads.append(payload)

        return payloads