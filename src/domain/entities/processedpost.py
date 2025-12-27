from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional, Dict, List

from .enum_source import Status, ChannelResultStatus

# NOTE: аналог SendResult
@dataclass
class PayloadResult:
    payload_index: int
    success: bool
    message_id: Optional[str] = None
    error: Optional[str] = None
    sent_at: Optional[datetime] = None

@dataclass
class ChannelResult:
    channel_id: str
    status: ChannelResultStatus = ChannelResultStatus.PENDING
    attempts: int = 0
    last_error: Optional[str] = None
    message_ids: List[str] = field(default_factory=list)

    payload_results: List[PayloadResult] = field(default_factory=list)

    def add_payload_result(self, pr: PayloadResult):
        self.payload_results.append(pr)
        if pr.success:
            if pr.message_id:
                self.message_ids.append(pr.message_id)
        else:
            self.attempts += 1
            self.last_error = pr.error

        # recompute channel status:
        if not self.payload_results:
            self.status = ChannelResultStatus.PENDING
        else:
            successes = sum(1 for p in self.payload_results if p.success)
            if successes == 0:
                self.status = ChannelResultStatus.FAILED
            elif successes == len(self.payload_results):
                self.status = ChannelResultStatus.OK
            else:
                self.status = ChannelResultStatus.PARTIAL

""" DTO: агрегат состояний обработки перехваченного с VK поста (для учёта посылок в несколько TG каналов) """
@dataclass
class ProcessedPost:
    post_id: str
    #self.payload_hash = payload_hash # Генерируется на основе контента; позволяет отслеживать изменения в посте (на будущее)
    
    # Данные об отправке поста в tg-каналы
    channel_results: Dict[str, ChannelResult] = field(default_factory=dict)
    #self.attempts: Dict[str, int] = {}
    #self.results_per_channel: Dict[str, ChannelResultStatus] = {}
    #self.channel_message_ids: Dict[str, str] = {}
    #self.channel_errors: Dict[str, str] = {}

    status: Status = Status.PENDING
    last_error: Optional[str] = None
    
    started_at: Optional[datetime] = field(default_factory=datetime.now)
    finished_at: Optional[datetime] = None

    # Результат отправки Payload'ов для определенного поста в определенный tg-канал (или создаем)
    def ensure_channel(self, channel_id: str) -> ChannelResult:
        if channel_id not in self.channel_results:
            self.channel_results[channel_id] = ChannelResult(channel_id=channel_id)
        return self.channel_results[channel_id]
    
    # Добавляем результат
    def add_send_result(self, channel_id: str, payload_index: int, success: bool,
                        message_id: Optional[str] = None, error: Optional[str] = None,
                        sent_at: Optional[datetime] = None):
        ch = self.ensure_channel(channel_id)
        pr = PayloadResult(
            payload_index=payload_index,
            success=success,
            message_id=message_id,
            error=error,
            sent_at=sent_at or (datetime.now(timezone.utc) if success else None)
        )
        ch.add_payload_result(pr)
        # update last_error if any
        if error:
            self.last_error = error

        # пересчитать общий статус
        self.status = self.compute_overall_status()
        # если все каналы уже не PENDING -> finished_at
        if all(c.status != ChannelResultStatus.PENDING for c in self.channel_results.values()):
            self.finished_at = datetime.now(timezone.utc)


    """Используется в StatusSyncService"""
    def update_channel_status(self, channel_id: str, status: ChannelResultStatus, 
                              error: Optional[str] = None, message_id: Optional[str] = None):
        ch = self.ensure_channel(channel_id)
        ch.status = status
        if status == ChannelResultStatus.OK and message_id:
            ch.message_ids.append(message_id)
        if status == ChannelResultStatus.FAILED:
            ch.attempts += 1
            ch.last_error = error
            self.last_error = error

        # пересчитать общий статус
        self.status = self.compute_overall_status()
        if all(c.status != ChannelResultStatus.PENDING for c in self.channel_results.values()):
            self.finished_at = datetime.now(timezone.utc)


    def get_status_for_channel(self, channel_id: str) -> Optional[ChannelResultStatus]:
        ch = self.channel_results.get(channel_id)
        return ch.status if ch else None

    def compute_overall_status(self) -> Status:
        if not self.channel_results:
            return Status.PENDING

        vals = {ch.status for ch in self.channel_results.values()}
        # if all OK
        if vals == {ChannelResultStatus.OK}:
            return Status.SUCCESS
        # if all FAILED
        if vals == {ChannelResultStatus.FAILED}:
            return Status.FAILED
        # if mixture OK + FAILED or some PENDING exist -> PARTIAL or PROCESSING
        if ChannelResultStatus.PENDING in vals:
            return Status.PENDING
        # mixture of OK and FAILED or hase PARTIAL
        if (ChannelResultStatus.OK in vals and ChannelResultStatus.FAILED in vals) or (ChannelResultStatus.PARTIAL in vals):
            return Status.PARTIAL
        # fallback
        return Status.PROCESSING