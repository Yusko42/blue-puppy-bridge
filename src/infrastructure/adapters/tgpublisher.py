from domain.ports.i_tgpublisher import ITgPublisher
from domain.ports.i_logrecorder import ILogRecorder
from domain.ports.clients.tg_iface import ITgClient
from domain.entities.payload import Payload
from domain.entities.enum_source import TgMediaType
from domain.entities.processedpost import PayloadResult

from .sendstrategy import *

from typing import Optional, List, Any
import time

from datetime import datetime, timezone

class TgPublisher(ITgPublisher):
    STRATEGY_MAP = {
        TgMediaType.TEXT: TextSendStrategy(),
        TgMediaType.MEDIA_ALBUM: MediaGroupSendStrategy(),
        TgMediaType.ANIMATION: AnimationSendStrategy(),
        TgMediaType.POLL: PollSendStrategy(),
        TgMediaType.DOC: DocumentSendStrategy(),
    }

    def __init__(self, tg_client: ITgClient, logger: Optional[ILogRecorder] = None, send_interval_s: float = 0.0, max_retries: int = 0):
        self.tg_client = tg_client
        self.log = logger
        self.send_interval_s = float(send_interval_s)
        self.max_retries = int(max_retries)

    def publish_post(self, channel_id: str, payloads: List[Payload], vk_post_id: str) -> List[PayloadResult]:
        if not payloads:
            if self.log:
                self.log.warning("No payloads to publish", channel_id=channel_id, post_id=vk_post_id)
            return []
        
        if self.log:
            self.log.info("Starting publication", channel_id=channel_id, count=len(payloads), post_id=vk_post_id)
        
        results: List[PayloadResult] = []
        # Пытаемся отправить пост
        for i, payload in enumerate(payloads):
            try:
                result = self._send_single_payload(channel_id, payload, i, vk_post_id)
                results.append(result)
            except Exception as e:
                if self.log:
                    self.log.exception("Unexpected error publishing payload", post_id=vk_post_id, channel_id=channel_id, payload_index=i)
                results.append(PayloadResult(
                    payload_index=i,
                    success=False,
                    error="internal error"
                ))
            if self.send_interval_s > 0:
                time.sleep(self.send_interval_s)

        success_count = sum(1 for r in results if r.success)
        if self.log:
            self.log.info("Publication finished", channel_id=channel_id, post_id=vk_post_id, successful=success_count, total=len(payloads))
        return results
    
    def _extract_message_ids(self, send_result: Any) -> List[str]:
        if not send_result:
            return []
        if isinstance(send_result, list):
            ids = []
            for item in send_result:
                if hasattr(item, "message_id"):
                    ids.append(str(getattr(item, "message_id")))
                elif isinstance(item, str):
                    ids.append(item)
            return ids
        if hasattr(send_result, "message_id"):
            return [str(getattr(send_result, "message_id"))]
        if isinstance(send_result, str):
            return [send_result]
        return []
    
    def _send_single_payload(self, channel_id: str, payload: Payload, index: int, vk_post_id: str):
        # Выбираем стратегию по media_type
        strategy = self.STRATEGY_MAP.get(payload.media_type)
        
        if not strategy:
            error_msg = f"Unknown media type: {payload.media_type}"
            if self.log:
                self.log.warning(error_msg, post_id=vk_post_id, payload_index=index)
            return PayloadResult(
                payload_index=index,
                success=False,
                error=error_msg
            )
        
        if payload.is_empty():
            if self.log:
                self.log.info("Skipping empty payload", post_id=vk_post_id, payload_index=index)
        
            return PayloadResult(
                payload_index=index,
                success=False,
                error="Empty payload"
            )

        try:    
            # Вызываем стратегию отправки
            success = strategy.send(self.tg_client, channel_id, payload)

            message_ids = self._extract_message_ids(success)
            message_id = message_ids[0] if message_ids else None

            # Из возвращённого Message получаем ID сообщения в Telegram 
            if isinstance(success, list) and success:
                message_id = success[0].message_id
            else:
                message_id = getattr(success, 'message_id', None)
            
            if message_id:
                if self.log:
                    self.log.debug(f"Successfully sent payload {index} ({payload.media_type})")
                return PayloadResult(
                    payload_index=index,
                    success=True,
                    message_id=message_id,
                    sent_at=datetime.now(timezone.utc)
                )
            else:
                err = f"Strategy reported no message ids for media_type={payload.media_type}"
                if self.log:
                    self.log.warning(err, post_id=vk_post_id, payload_index=index)
                return PayloadResult(payload_index=index, 
                                     success=False, 
                                     error=err
                                     )
        except Exception as e:
            if self.log:
                self.log.exception("Error while sending payload", post_id=vk_post_id, channel_id=channel_id, payload_index=index, error=str(e))
            return PayloadResult(payload_index=index, 
                                 success=False, 
                                 error=str(e)
                                 )