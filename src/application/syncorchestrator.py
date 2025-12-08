# надо будет вытпскивать именно классы
from domain.ports .i_vkfetcher import IVkFetcher
from domain.ports.i_tgpublisher import ITgPublisher
from domain.ports.i_logrecorder import ILogRecorder
from domain.ports.i_notificationsvc import INotificationService
from domain.entities.processedpost import ProcessedPost
from domain.ports.i_processedpostrepo import IProcessedPostRepository

from application.postprocessor import PostProcessor

from typing import Optional, List

class SyncOrchestrator:
    def __init__(self, vk_fetcher: IVkFetcher, post_processor: PostProcessor, tg_publisher: ITgPublisher,
                 log_recorder: ILogRecorder, notification_src: INotificationService, _processed_repo: IProcessedPostRepository):
        self._vk_fetcher = vk_fetcher
        self._post_processor = post_processor
        self._tg_publisher = tg_publisher
        self._log_recorder = log_recorder
        self._notification_src = notification_src
        self._processed_repo = _processed_repo

    def run_cycle(self, domain: str, count: int, channels: list): # Каналы от Scheduler -> SettingsProvider
        posts = self._vk_fetcher.fetch_posts(domain, count) # List of Post objects
        for p in posts:
            # 1) Try to reserve/insert processed_post atomically
            created = self._processed_repo.insert_if_not_exists(p.post_id, payload_hash=p.hash)
            if not created:
                pp: ProcessedPost | None = self._processed_repo.load(p.post_id)
                if pp is None: # No data about this post in DB
                    continue
                # skip if already success & same payload
                if pp.status == "success" and pp.payload_hash == p.hash:
                    continue
                # else maybe reprocess/continue
            else:
                pp = ProcessedPost(p.post_id)
                self._processed_repo.save(pp)

            # 2) prepare payload
            payloads = self._post_processor.process_post(p) # Array of payloads

            # 3) publish to channels (parallel, but collect per-channel results)
            for channel in channels:
                results = self._tg_publisher.publish_post(channel, payloads) 

            # 4) write per-channel results
            for r in results:
                self._processed_repo.mark_channel_result(p.post_id, r.chat_id, r.status, r.message_id, r.error)

            # 5) finalize
            pp = self._processed_repo.load(p.post_id)  # reload or use in-memory pp updated by repo
            pp.finalize()
            self._processed_repo.save(pp)

            self._log_recorder.append(...)  # optional human-readable log
