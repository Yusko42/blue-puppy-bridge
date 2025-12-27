#from domain.entities.sendresult import SendResult
from domain.entities.processedpost import ProcessedPost
from domain.ports.i_processedpostrepo import IProcessedPostRepository
from domain.entities.enum_source import ChannelResultStatus

from typing import Optional

from datetime import datetime, timezone

import logging #TODO: ЗАМЕНИТЬ НА СВОЕ

class StatusSyncService:
    def __init__(self, processed_post_repo: IProcessedPostRepository, logger: Optional[logging.Logger] = None):
        self.processed_post_repo = processed_post_repo
        self.logger = logger or logging.getLogger(__name__) # TODO: ЗАМЕНИТЬ НА СВОЙ ЛОГГЕР
    
    # Один пост для одного канала может быть разбит на несколько Payload -> несколько PayloadResult.
    # Пока что тут операция синхронизации на каждый PayloadResult
    def sync_statuses(self, post_id: str, channel_id: str, payload_index: int, success: bool,
                        message_id: Optional[str] = None, error: Optional[str] = None,
                        sent_at: Optional[datetime] = None) -> Optional[ProcessedPost]:
        try:
            # 1. Получаем из DB / создаём PP по post_id [LOAD]
            processed_post = self.processed_post_repo.load(post_id)
            if not processed_post:
                processed_post = ProcessedPost(post_id=post_id)
                processed_post.started_at = datetime.now(timezone.utc)
            
            # 2. Загружаем данные с результатами [CHANGE]
            processed_post.add_send_result(channel_id=channel_id, payload_index= payload_index,
                                            success=success, message_id=message_id, error=error,
                                            sent_at=sent_at)
            
            # 3. Сохраняем изменения [SAVE]
            self.processed_post_repo.save(processed_post)
            self._log_post_summary(processed_post)

            # Возвращаем созданный PP
            return processed_post
        except Exception as e:
            self.logger.exception("Failed to sync status for post %s (channel=%s, payload=%s)",
                                  post_id, channel_id, payload_index)
            return None
    
    def _log_post_summary(self, processed_post: ProcessedPost):
        """Логирует сводку по статусам поста"""
        stats = {
            ChannelResultStatus.OK: 0,
            ChannelResultStatus.FAILED: 0,
            ChannelResultStatus.PARTIAL: 0,
            ChannelResultStatus.PROCESSING: 0,
            ChannelResultStatus.PENDING: 0
        }
        
        for ch in processed_post.channel_results.values():
            st = ch.status
            if st in stats:
                stats[st] += 1
        
        self.logger.info(
            "Post %s summary: OK=%d, FAILED=%d, PARTIAL=%d, PROCESSING=%d, PENDING=%d, Overall=%s",
            processed_post.post_id,
            stats[ChannelResultStatus.OK],
            stats[ChannelResultStatus.FAILED],
            stats[ChannelResultStatus.PARTIAL],
            stats[ChannelResultStatus.PROCESSING],
            stats[ChannelResultStatus.PENDING],
            processed_post.status.value if processed_post.status else "unknown"
        )


