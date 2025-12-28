import pytest
from unittest.mock import MagicMock
from application.syncorchestrator import SyncOrchestrator
from domain.entities.post import Post
from domain.entities.payload import Payload
from domain.entities.enum_source import TgMediaType

from datetime import datetime, timezone

@pytest.fixture
def make_orchestrator():
    def _factory():
        vk = MagicMock()
        postproc = MagicMock()
        tgpub = MagicMock()
        log = MagicMock()
        notifier = MagicMock()
        repo = MagicMock()
        status_sync = MagicMock()
        settings = MagicMock()

        orchestrator = SyncOrchestrator(
            vk_fetcher=vk,
            post_processor=postproc,
            tg_publisher=tgpub,
            log_recorder=log,
            notification_src=notifier,
            processed_post_repo=repo,
            status_sync_service=status_sync,
            settings_provider=settings
        )
        return orchestrator, vk, postproc, tgpub, log, notifier, repo, status_sync, settings
    return _factory

def test_skip_already_processed(make_orchestrator):
    orchestrator, vk, postproc, tgpub, log, notifier, repo, status_sync, settings = make_orchestrator()
    # settings
    settings.get_sync_settings.return_value = MagicMock(vk=MagicMock(group_id="g"), telegram=MagicMock(channels=[MagicMock(channel_id="c")]), posts_limit=1, start_time=None)
    # vk returns one post
    post = Post(post_id="p1", vk_group_id="g", created_at=datetime.now(timezone.utc), text="x", attachments=[])
    vk.fetch_posts.return_value = [post]
    repo.insert_if_not_exists.return_value = False  # already processed

    processed = orchestrator.run_cycle()

    repo.insert_if_not_exists.assert_called_once_with(post_id="p1")
    tgpub.publish_post.assert_not_called()

def test_publish_success_calls_status_sync(make_orchestrator):
    orchestrator, vk, postproc, tgpub, log, notifier, repo, status_sync, settings = make_orchestrator()
    settings.get_sync_settings.return_value = MagicMock(vk=MagicMock(group_id="g"), telegram=MagicMock(channels=[MagicMock(channel_id="c")]), posts_limit=1, start_time=None)
    post = Post(post_id="p2", vk_group_id="g", created_at=datetime.now(timezone.utc), text="x", attachments=[])
    vk.fetch_posts.return_value = [post]
    repo.insert_if_not_exists.return_value = True
    payload = Payload(media_type=TgMediaType.TEXT, text="t") 
    postproc.process_post.return_value = [payload]
    # publisher returns a simple object with payload_index and success
    res = MagicMock(payload_index=0, success=True, message_id="m", error=None, sent_at=None)
    tgpub.publish_post.return_value = [res]

    orchestrator.run_cycle()

    status_sync.sync_statuses.assert_called_with(post_id="p2", channel_id="c", payload_index=0, success=True, message_id="m", error=None, sent_at=None)
