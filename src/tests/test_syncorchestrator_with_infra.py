from types import SimpleNamespace
from unittest.mock import MagicMock, AsyncMock
from datetime import datetime, timezone
import pytest

from application.syncorchestrator import SyncOrchestrator

from domain.entities.post import Post
from domain.entities.payload import Payload
from domain.entities.enum_source import TgMediaType
from domain.entities.processedpost import PayloadResult

def make_settings(vk_group_id="vk_group", tg_channels=None, posts_limit=5, start_time=None):
    if tg_channels is None:
        # channel objects may have attribute channel_id or id; use channel_id
        tg_channels = [SimpleNamespace(channel_id="tg_1")]
    vk_cfg = SimpleNamespace(group_id=vk_group_id)
    tg_cfg = SimpleNamespace(bot_token="bot_token", channels=tg_channels)
    return SimpleNamespace(vk=vk_cfg, telegram=tg_cfg, posts_limit=posts_limit, start_time=start_time or datetime.now(timezone.utc))


@pytest.fixture
def common_mocks():
    vk_fetcher = MagicMock()
    post_processor = MagicMock()
    tg_publisher = MagicMock()
    log_recorder = MagicMock()
    notification_src = MagicMock()
    processed_post_repo = MagicMock()
    status_sync = MagicMock()
    settings_provider = MagicMock()
    return {
        "vk_fetcher": vk_fetcher,
        "post_processor": post_processor,
        "tg_publisher": tg_publisher,
        "log_recorder": log_recorder,
        "notification_src": notification_src,
        "processed_post_repo": processed_post_repo,
        "status_sync": status_sync,
        "settings_provider": settings_provider
    }


def make_post(post_id="vk_1", text="hello"):
    return Post(
        post_id=post_id,
        vk_group_id="vk_group",
        created_at=datetime.now(timezone.utc),
        text=text,
        attachments=[]
    )


def test_skip_already_processed(common_mocks):
    m = common_mocks
    settings = make_settings()
    m["settings_provider"].get_sync_settings.return_value = settings

    # fetch returns one post
    post = make_post("p1")
    m["vk_fetcher"].fetch_posts.return_value = [post]

    # repo reports already processed
    m["processed_post_repo"].insert_if_not_exists.return_value = False

    orch = SyncOrchestrator(
        vk_fetcher=m["vk_fetcher"],
        post_processor=m["post_processor"],
        tg_publisher=m["tg_publisher"],
        log_recorder=m["log_recorder"],
        notification_src=m["notification_src"],
        processed_post_repo=m["processed_post_repo"],
        status_sync_service=m["status_sync"],
        settings_provider=m["settings_provider"]
    )

    processed_ids = orch.run_cycle()

    # ensure we attempted to claim processing and then skipped publish
    m["processed_post_repo"].insert_if_not_exists.assert_called_once_with(post_id="p1")
    m["tg_publisher"].publish_post.assert_not_called()
    # returned list should be empty (nothing processed)
    assert processed_ids == []


def test_publish_success_calls_status_sync(common_mocks):
    m = common_mocks
    settings = make_settings(tg_channels=[SimpleNamespace(channel_id="c1")])
    m["settings_provider"].get_sync_settings.return_value = settings

    post = make_post("p2")
    m["vk_fetcher"].fetch_posts.return_value = [post]
    m["processed_post_repo"].insert_if_not_exists.return_value = True

    # processor returns one payload
    payload = Payload(media_type=TgMediaType.TEXT, text="hi", entities=[])
    m["post_processor"].process_post.return_value = [payload]

    # publisher returns one PayloadResult-like object
    pr = SimpleNamespace(payload_index=0, success=True, message_id="msg-1", error=None, sent_at=None)
    m["tg_publisher"].publish_post.return_value = [pr]

    orch = SyncOrchestrator(
        vk_fetcher=m["vk_fetcher"],
        post_processor=m["post_processor"],
        tg_publisher=m["tg_publisher"],
        log_recorder=m["log_recorder"],
        notification_src=m["notification_src"],
        processed_post_repo=m["processed_post_repo"],
        status_sync_service=m["status_sync"],
        settings_provider=m["settings_provider"]
    )

    processed_ids = orch.run_cycle()

    # status_sync should be called for the returned PayloadResult
    m["status_sync"].sync_statuses.assert_called()
    called_args, called_kwargs = m["status_sync"].sync_statuses.call_args
    assert called_kwargs.get("post_id") == "p2" or (len(called_args) >= 1 and called_args[0] == "p2")
    # ensure publisher was invoked
    m["tg_publisher"].publish_post.assert_called_once()
    # processed id appended
    assert "p2" in processed_ids


def test_publish_raises_marks_all_payloads_failed(common_mocks):
    m = common_mocks
    settings = make_settings(tg_channels=[SimpleNamespace(channel_id="cA")])
    m["settings_provider"].get_sync_settings.return_value = settings

    post = make_post("p3")
    m["vk_fetcher"].fetch_posts.return_value = [post]
    m["processed_post_repo"].insert_if_not_exists.return_value = True

    # two payloads to be sent
    payload_a = Payload(media_type=TgMediaType.TEXT, text="a", entities=[])
    payload_b = Payload(media_type=TgMediaType.TEXT, text="b", entities=[])
    m["post_processor"].process_post.return_value = [payload_a, payload_b]

    # publisher raises network error
    m["tg_publisher"].publish_post.side_effect = Exception("network")

    orch = SyncOrchestrator(
        vk_fetcher=m["vk_fetcher"],
        post_processor=m["post_processor"],
        tg_publisher=m["tg_publisher"],
        log_recorder=m["log_recorder"],
        notification_src=m["notification_src"],
        processed_post_repo=m["processed_post_repo"],
        status_sync_service=m["status_sync"],
        settings_provider=m["settings_provider"]
    )

    processed_ids = orch.run_cycle()

    # status_sync.sync_statuses must be called 2 times (one per payload) to record failures
    assert m["status_sync"].sync_statuses.call_count == 2
    # Each call should indicate success=False for that payload index (we check at least one)
    calls = m["status_sync"].sync_statuses.call_args_list
    found_failed = any(call.kwargs.get("success") is False or (len(call.args) >= 4 and call.args[3] is False) for call in calls)
    assert found_failed

    # ensure processed id added (we still mark it processed even on failures in current logic)
    assert "p3" in processed_ids


def test_postprocessor_exception_triggers_notification(common_mocks):
    m = common_mocks
    settings = make_settings()
    m["settings_provider"].get_sync_settings.return_value = settings

    post = make_post("p4")
    m["vk_fetcher"].fetch_posts.return_value = [post]
    m["processed_post_repo"].insert_if_not_exists.return_value = True

    # Simulate error while processing
    m["post_processor"].process_post.side_effect = Exception("processing error")

    orch = SyncOrchestrator(
        vk_fetcher=m["vk_fetcher"],
        post_processor=m["post_processor"],
        tg_publisher=m["tg_publisher"],
        log_recorder=m["log_recorder"],
        notification_src=m["notification_src"],
        processed_post_repo=m["processed_post_repo"],
        status_sync_service=m["status_sync"],
        settings_provider=m["settings_provider"]
    )

    processed_ids = orch.run_cycle()

    # notification service should be called with notify_error
    assert m["notification_src"].notify_error.called
    # processing for that post should not raise to caller
    assert "p4" not in processed_ids  # since processing failed before payloads published
