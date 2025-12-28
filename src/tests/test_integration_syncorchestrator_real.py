import os
import pytest
from datetime import datetime, timezone
from types import SimpleNamespace

from tests.fakes.fake_fr_fetcher import FakeVkFetcher

from infrastructure.adapters.logrecorder import ConsoleLogRecorder
from infrastructure.tg_client_sync_adapter import TgClientSyncAdapterSimple
from infrastructure.vk_client import VkClient
from infrastructure.adapters.db.database import Database
from infrastructure.adapters.db.processedpostrepo import ProcessedPostRepository
from infrastructure.adapters.notificationsvc import ConsoleNotificationService

from .fakes.fake_settingsprovider import FakeSettingsProvider

from application.postprocessor import PostProcessor
from application.statussyncservice import StatusSyncService
from infrastructure.adapters.tgpublisher import TgPublisher
from application.syncorchestrator import SyncOrchestrator
from domain.entities.config.config import AppConfig, VkConfig, TgConfig, TgChannelConfig
from domain.entities.token import Token

from domain.entities.post import Post

# Триггер, чтобы тест не запускался случайно
RUN = "1"

pytestmark = pytest.mark.skipif(not RUN, reason="Integration tests with real VK/TG are disabled. Set RUN_REAL_INTEGRATION_TESTS=1 to enable.")

def make_post(post_id="vk_1", text="hello"):
    return Post(
        post_id=post_id,
        vk_group_id="vk_group",
        created_at=datetime.now(timezone.utc),
        text=text,
        attachments=[]
    )

def load_env_config():
    vk_token = ""
    vk_group_id = "club"
    tg_token = ""
    tg_channel_id = "#@test_for_my_bot_channel"  # chat id or @channel

    vk_cfg = VkConfig(admin_token=Token(vk_token), group_id=vk_group_id)
    tg_channel = TgChannelConfig(channel_id=str(tg_channel_id), name="integration-test")
    tg_cfg = TgConfig(bot_token=Token(tg_token), channels=[tg_channel])
    cfg = AppConfig(start_time=datetime(1970,1,1, tzinfo=timezone.utc), vk=vk_cfg, telegram=tg_cfg, posts_limit=1)
    return cfg

def test_syncorchestrator_end_to_end(tmp_path):
    # prepare config
    cfg = load_env_config()

    # logger
    log = ConsoleLogRecorder(name="integration", level=20)

    # vk client (sync)
    vk_client = VkClient(access_token=cfg.vk.admin_token.id, logger=log)

    # tg sync adapter (threaded runner)
    tg_adapter = TgClientSyncAdapterSimple(token=cfg.telegram.bot_token.id, logger=log)

    # publisher (sync)
    tg_publisher = TgPublisher(tg_client=tg_adapter, logger=log, send_interval_s=0.0, max_retries=0)

    # DB — file in tmp_path so results persist for inspection
    db_file = tmp_path / "integration.db"
    db_url = f"sqlite:///{db_file}"
    db = Database.create_session_factory(db_url)
    session_factory = db.get_session

    processed_repo = ProcessedPostRepository(session_factory)

    # services
    post_processor = PostProcessor()
    status_sync = StatusSyncService(processed_repo)

    # notification: use console or tg notifier to admin
    notifier = ConsoleNotificationService(logger=log)
    # optionally: notifier = TgNotificationService(tg_adapter, admin_chat_id=cfg.telegram.channels[0].id, logger=log)

    # settings provider stub
    fake_settings = FakeSettingsProvider(
            AppConfig(
                start_time=cfg.start_time,
                vk=VkConfig(group_name=cfg.vk.group_name, admin_token=cfg.vk.admin_token, group_id=cfg.vk.group_id),
                telegram=TgConfig(bot_token=cfg.telegram.bot_token, channels=cfg.telegram.channels),
                posts_limit=cfg.posts_limit,
                sync_period= cfg.sync_period,
            )
        )

    fake = FakeVkFetcher(posts=[make_post("p1")])

    # Orchestrator
    orchestrator = SyncOrchestrator(
        vk_fetcher=fake,
        post_processor=post_processor,
        tg_publisher=tg_publisher,
        log_recorder=log,
        notification_src=notifier,
        processed_post_repo=processed_repo,
        status_sync_service=status_sync,
        settings_provider=fake_settings
    )

    # run single cycle
    processed_ids = orchestrator.run_cycle()

    # basic assertions: no exceptions, processed_ids is a list (may be empty if no new posts)
    assert isinstance(processed_ids, list)
    # If any posts were processed, they should exist in DB — check first id
    if processed_ids:
        first = processed_ids[0]
        loaded = processed_repo.load(first)
        assert loaded is not None
        assert loaded.post_id == first

    print("bye")

    # cleanup: stop threaded tg adapter cleanly