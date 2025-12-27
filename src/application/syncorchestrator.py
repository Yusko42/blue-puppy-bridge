from domain.ports.i_vkfetcher import IVkFetcher
from domain.ports.i_tgpublisher import ITgPublisher
from domain.ports.i_logrecorder import ILogRecorder
from domain.ports.i_notificationsvc import INotificationService
from domain.ports.i_processedpostrepo import IProcessedPostRepository
from domain.ports.i_settingsprovider import ISettingsProvider

from application.postprocessor import PostProcessor
from application.statussyncservice import StatusSyncService

from domain.entities.payload import Payload
from domain.entities.post import Post

from typing import List

class SyncOrchestrator:
    def __init__(self, vk_fetcher: IVkFetcher, post_processor: PostProcessor, tg_publisher: ITgPublisher,
                 log_recorder: ILogRecorder, notification_src: INotificationService, processed_post_repo: IProcessedPostRepository,
                 status_sync_service: StatusSyncService, settings_provider: ISettingsProvider):
        self.vk_fetcher = vk_fetcher
        self.post_processor = post_processor
        self.tg_publisher = tg_publisher
        self.log = log_recorder
        self.notification_src = notification_src
        self.processed_post_repo = processed_post_repo
        self.status_sync = status_sync_service
        self.settings_provider = settings_provider

    def run_cycle(self): # Каналы от SettingsProvider
        self.log.info("SyncOrchestrator: run_cycle start")
        processed_post_ids: List[str] = []

        config = self.settings_provider.get_sync_settings()

        if config.vk is None:
            self.log.info("No VK config, skipping sync cycle")
            return processed_post_ids
        if config.telegram is None:
            self.log.info("No Telegram config, skipping sync cycle")
            return processed_post_ids
        
        vk_group_id = config.vk.group_id
        tg_channels = [
            getattr(ch, "channel_id", getattr(ch, "id", None))
            for ch in config.telegram.channels or []
        ]
        tg_channels = list(dict.fromkeys([c for c in tg_channels if c is not None]))

        limit = config.posts_limit
        since = config.start_time

        try:
            posts = self.vk_fetcher.fetch_posts(vk_group_id=vk_group_id, limit=limit, since=since)
            self.log.info(f"Fetched {len(posts)} posts from VK (group={vk_group_id}, since={since})")
        except Exception as e:
            self.log.exception("VK fetch failed", error=str(e), vk_group_id=vk_group_id)
            if self.notification_src:
                self.notification_src.notify_error(title="VK fetch failed", message=str(e), metadata={"vk_group": vk_group_id})
            return processed_post_ids
        
        self.log.info(f"Posts: {len(posts)}")
        for post in posts:
            post_id = getattr(post, "post_id", None)
            try:
                if post_id is None:
                    self.log.info("Post ID is None, skipping")
                    continue
                # claim processing (idempotency)
                self.log.info(f"SyncOrchestrator: Ready to get/create PP for post {post_id}")
                owned = self.processed_post_repo.insert_if_not_exists(post_id=post_id)
                self.log.info(f"SyncOrchestrator: Get PP for post {post_id}")
                if not owned:
                    self.log.info("Post already processed, skipping", post_id=post_id)
                    continue

                self.log.info(f"SyncOrchestrator: ready to process post {post_id}")
                payloads: List[Payload] = self.post_processor.process_post(post)
                self.log.info(f"SyncOrchestrator: get {len(payloads)} payload(s) for {post_id}")
                if not payloads:
                    # nothing to send — still mark as processed
                    self.log.info("Post produced no payloads; marking as processed", post_id=post_id)
                    processed_post_ids.append(post_id)
                    continue
                
                self.log.info(f"SyncOrchestrator: ready to send payloads to {len(tg_channels)} channel(s)")
                for channel_id in tg_channels:
                    self.sync_post_to_channels(
                        payloads, channel_id, post_id
                    )
                self.log.info(f"SyncOrchestrator: payloads to {len(tg_channels)} channel(s) sent")

                processed_post_ids.append(post_id)
            except Exception as e:
                self.log.error(
                    "SyncOrchestrator: Post processing failed",
                    post_id=post.post_id,
                    error=str(e)
                )
                if self.notification_src:
                    self.notification_src.notify_error(
                        title="error",
                        message=f"Post {post.post_id} failed: {e}"
                    )
        self.log.info("SyncOrchestrator: run_cycle end")
        return processed_post_ids

    def sync_post_to_channels(self, payloads: List[Payload], channel_id: str, vk_post_id: str): 
        # Получаем список PayloadResult связаннык по post_id и channel_id
        try:
            results = self.tg_publisher.publish_post(
                channel_id=channel_id,
                payloads=payloads,
                vk_post_id=vk_post_id
            )
            if results is None:
                results = []
        except Exception as e:
            # network or client error: mark all payloads as failed for this channel
            self.log.exception("Publish failed", post_id=vk_post_id, channel_id=channel_id, error=str(e))
            # record failures for each payload
            for idx, _ in enumerate(payloads):
                try:
                    self.status_sync.sync_statuses(
                        post_id=vk_post_id,
                        channel_id=channel_id,
                        payload_index=idx,
                        success=False,
                        message_id=None,
                        error=str(e),
                        sent_at=None
                    )
                except Exception:
                    self.log.exception("Publish failed, Failed to persist result", post_id=vk_post_id, channel_id=channel_id)
            # notify, continue to next channel
            if self.notification_src:
                self.notification_src.notify_error(
                    title="Publish failed",
                    message=f"Post {vk_post_id} -> channel {channel_id} failed: {e}",
                    metadata={"post_id": vk_post_id, "channel_id": channel_id}
                )
            return

        for r in results:
            try:
                self.status_sync.sync_statuses(
                    post_id=vk_post_id,
                    channel_id=channel_id,
                    payload_index=getattr(r, "payload_index"),
                    success=bool(getattr(r, "success")),
                    message_id=getattr(r, "message_id", None),
                    error=getattr(r, "error", None),
                    sent_at=getattr(r, "sent_at", None)
                )
            except Exception:
                self.log.exception("Failed to persist send result", post_id=vk_post_id, channel_id=channel_id)