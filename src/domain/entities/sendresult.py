from dataclasses import dataclass

from typing import Optional

#NOTE: аля payloadResult в processedpost.py, в отрыве от processedpost
#TODO: технически, можно удалить, так как инфа о channel_id и post_id берётся в контексте отправки ОДНОГО поста в ОДИН канал
# (как раз в рамках ответственности TgPublisher). То есть, в Orchestrator запускается цикл отправки сообщений по channel_id и post_id
# и каждый вызов метода TgPub выдаёи PayloadResult, который можно будет прикрепить в соответствующее место в ProcessedPost (с ) и...

#а, его можно удалить лол. все равно PayloadResult создается в рамках PP, а эти данные ну просто передадим в функцию у PP пахахх 
#@dataclass
#class SendResult:
#    """Результат отправки одного Payload"""
#    channel_id: str     # ID канала-получателя в Telegram
#    post_id: str        # ID исходного поста VK
#    payload_index: int
#    success: bool
#    message_id: Optional[str] = None
#    error: Optional[str] = None