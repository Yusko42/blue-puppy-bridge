from dataclasses import dataclass
from enum_source import Status, ChannelResultStatus
from datetime import datetime
from typing import Optional, Dict

""" Domain object: агрегат состояний обработки перехваченного с VK поста (для учёта посылок в несколько TG каналов) """
class ProcessedPost:
    def __init__(self, post_id: str, payload_hash = None):
        self.post_id: str = post_id
        self.payload_hash = payload_hash # Генерируется на основе контента; позволяет отслеживать изменения в посте (на будущее)
        self.attempts: int = 0
        
        self.results_per_channel: Dict[str, ChannelResultStatus] = {}
        self.channel_message_ids: Dict[str, str] = {}
        self.channel_errors: Dict[str, str] = {}

        self.last_error: Optional[str] = None
        self.status: Status = Status.PENDING
        
        self.started_at: datetime
        self.finished_at: Optional[datetime] = None

    def mark_pending(self, channel_id: str):
        self.results_per_channel[channel_id] = ChannelResultStatus.PENDING

    def mark_success(self, channel_id: str):
        self.results_per_channel[channel_id] = ChannelResultStatus.OK

    def mark_failed(self, channel_id: str, error: str):
        self.results_per_channel[channel_id] = ChannelResultStatus.FAILED
        self.attempts += 1
        self.last_error = error

    def compute_overall_status(self) -> Status:
        """Compute aggregate status based on per-channel results."""
        if not self.results_per_channel:
            return Status.PENDING

        vals = set(self.results_per_channel.values())
        # if all OK
        if vals == {ChannelResultStatus.OK}:
            return Status.SUCCESS
        # if all FAILED
        if vals == {ChannelResultStatus.FAILED}:
            return Status.FAILED
        # if mixture OK + FAILED or some PENDING exist -> PARTIAL or PROCESSING
        if ChannelResultStatus.PENDING in vals:
            # if there are successes so far, partial, else processing
            if ChannelResultStatus.OK in vals or ChannelResultStatus.FAILED in vals:
                return Status.PARTIAL
            return Status.PROCESSING
        # mixture of OK and FAILED
        if ChannelResultStatus.OK in vals and ChannelResultStatus.FAILED in vals:
            return Status.PARTIAL
        # fallback
        return Status.PROCESSING