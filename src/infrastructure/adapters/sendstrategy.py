from domain.ports.clients.tg_iface import ITgClient
from domain.entities.payload import Payload
from abc import ABC, abstractmethod

class ISendStrategy(ABC):
    @abstractmethod
    def send(self, client: ITgClient, chat_id: str, payload: Payload):
        pass

class TextSendStrategy(ISendStrategy):
    def send(self, client: ITgClient, chat_id: str, payload: Payload):
        #link_preview = None
        #if payload.media_group is not None:
        #    for attachment in payload.media_group:
        #        if attachment.type == "link":
        #            link_preview = attachment.url
        return client.send_text_message(
            channel_id=chat_id,
            text=payload.text,
            entities=payload.entities
        )

class MediaGroupSendStrategy(ISendStrategy):
    def send(self, client: ITgClient, chat_id: str, payload: Payload):
        if not payload.media_group:
            return False
        
        # Конвертируем Attachment в формат Telegram InputMedia (массивы URLs на медиа)
        photo_files = []
        video_files = []
        document_files = []
        animation_files = []

        for attachment in payload.media_group:
            media_type = attachment.type.value
            print(attachment.type.value)
            if media_type == 'photo':
                photo_files.append(attachment.url)
            elif media_type == 'video':
                video_files.append(attachment.url)
                print(attachment.url)
            elif media_type == 'doc':
                document_files.append(attachment.url)
            elif media_type == 'animation':
                animation_files.append(attachment.url)
        print("len video files", len(video_files))
        print("text: ", payload.text)
        
        return client.send_album_with_caption(
            channel_id=chat_id,
            photo_files=photo_files,
            video_files=video_files,
            document_files=document_files,
            animation_files=animation_files,           
            caption=payload.text,
            entities=payload.entities
        )

class AnimationSendStrategy(ISendStrategy):
    def send(self, client: ITgClient, chat_id: str, payload: Payload):
        if not payload.media_group or len(payload.media_group) != 1:
            return False
        
        return client.send_animation_message(
            channel_id=chat_id,
            animation_link=payload.media_group[0].url,
            caption=payload.text,
            entities=payload.entities
        )

class PollSendStrategy(ISendStrategy):
    def send(self, client: ITgClient, chat_id: str, payload: Payload):
        poll = payload.poll
        if not poll:
            return False
        
        return client.send_poll_message(
            channel_id=chat_id, 
            question=poll.question,
            options=poll.options,
            is_anonymous=poll.is_anonymous,
            multiple=poll.allows_multiple_answers
            )

class DocumentSendStrategy(ISendStrategy):
    def send(self, client: ITgClient, chat_id: str, payload: Payload):
        if not payload.media_group or len(payload.media_group) != 1:
            return False
        
        return client.send_document(
            channel_id=chat_id,
            document_url=payload.media_group[0].url,
            caption=payload.text,
            entities=payload.entities
        )

