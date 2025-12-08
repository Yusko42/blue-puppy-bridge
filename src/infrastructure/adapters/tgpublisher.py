from domain.ports.i_tgpublisher import ITgPublisher
from domain.tg_iface import ITgClient
from domain.entities.payload import Payload
from sendstrategy import *

from dataclasses import dataclass
from typing import Optional, List

import asyncio

@dataclass
class SendResult:
    """Результат отправки одного Payload"""
    channel_id: str
    post_id: str
    success: bool
    payload_index: int
    error: Optional[str] = None
    message_id: Optional[int] = None


class TgPublisher(ITgPublisher):
    STRATEGY_MAP = {
        'text': TextSendStrategy(),
        'photo': MediaGroupSendStrategy(),
        'video': MediaGroupSendStrategy(),
        'animation': AnimationSendStrategy(),
        'poll': PollSendStrategy(),
        'doc': DocumentSendStrategy(),
        'link': TextSendStrategy(),  # Ссылки как текст с превью
    }

    def __init__(self, tg_client: ITgClient, logger):
        self.tg_client = tg_client
        self.logger = logger # TODO: Добавить реализацию!

    async def publish_post(self, channel_id: str, payloads: List[Payload], vk_post_id: str) -> tuple:
        if not payloads:
            self.logger.warning(f"No payloads to publish to {channel_id}")
            return []
        
        self.logger.info(f"Starting publication of {len(payloads)} items to {channel_id}")
        
        results = []

        # Пытаемся отправить пост до определенного количества попыток.
        for i, payload in enumerate(payloads):
            try:
                result = await self._send_single_payload(channel_id, payload, i, vk_post_id)
                results.append(result)
                
                # Небольшая пауза между сообщениями кроме альбомов
                #if not payload.media_group or len(payload.media_group) <= 1:
                #    await asyncio.sleep(0.1)
            except Exception as e:
                self.logger.error(f"Failed to send payload {i}: {e}")
                results.append(SendResult(
                    channel_id=channel_id,
                    post_id=vk_post_id,
                    success=False,
                    payload_index=i,
                    error=str(e)
                ))

        success_count = sum(1 for r in results if r.success)
        self.logger.info(
            f"Publication to {channel_id} completed: {success_count}/{len(payloads)} successful"
        )
        
        return results
    
    async def _send_single_payload(self, channel_id: str, payload: Payload, index: int, vk_post_id: str):
        # Выбираем стратегию по media_type
        strategy = self.STRATEGY_MAP.get(payload.media_type)
        
        if not strategy:
            error_msg = f"Unknown media type: {payload.media_type}"
            self.logger.warning(error_msg)
            return SendResult(
                channel_id=channel_id,
                post_id=vk_post_id,
                success=False,
                payload_index=index,
                error=error_msg
            )
        
        try:
            # Проверяем, что Payload не пустой
            if payload.is_empty():
                return SendResult(
                    channel_id=channel_id,
                    post_id=vk_post_id,
                    success=False,
                    payload_index=index,
                    error="Empty payload"
                )
            
            # Вызываем стратегию отправки
            success = await strategy.send(self.tg_client, channel_id, payload)
            
            if success:
                self.logger.debug(f"Successfully sent payload {index} ({payload.media_type})")
                return SendResult(
                    channel_id=channel_id,
                    post_id=vk_post_id,
                    success=True,
                    payload_index=index
                )
            else:
                error_msg = f"Send strategy returned False for {payload.media_type}"
                self.logger.warning(error_msg)
                return SendResult(
                    channel_id=channel_id,
                    post_id=vk_post_id,
                    success=False,
                    payload_index=index,
                    error=error_msg
                )
                
        except Exception as e:
            self.logger.error(f"Error sending payload {index} ({payload.media_type}): {e}")
            return SendResult(
                channel_id=channel_id,
                post_id=vk_post_id,
                success=False,
                payload_index=index,
                error=str(e)
            )