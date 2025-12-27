from domain.ports.i_vkfetcher import IVkFetcher
from domain.ports.i_tgpublisher import ITgPublisher
from domain.ports.i_logrecorder import ILogRecorder
from domain.ports.i_notificationsvc import INotificationService
from domain.ports.i_processedpostrepo import IProcessedPostRepository
from domain.ports.i_settingsprovider import ISettingsProvider

# TODO: Перейти в порты!
from application.postprocessor import PostProcessor
from application.statussyncservice import StatusSyncService

from infrastructure.adapters.vkfetcher import VkFetcher

from .syncorchestrator import SyncOrchestrator
import threading

from infrastructure.tg_client import TgClient
from infrastructure.vk_client import VkClient

from domain.entities.config.config import AppConfig
from typing import Optional, Tuple



class Scheduler:
    def __init__(self, settings_provider: ISettingsProvider, log_repo: ILogRecorder,
                 vk_client_factory, tg_client_factory, tg_publisher_factory):
        self._settings = settings_provider
        self._log = log_repo

        self._vk_client_factory = vk_client_factory
        self._tg_client_factory = tg_client_factory
        self._tg_publisher_factory = tg_publisher_factory

        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()

    def start(self, post_processor: PostProcessor,
                 log_recorder: ILogRecorder, notification_src: INotificationService, processed_post_repo: IProcessedPostRepository,
                 status_sync_service: StatusSyncService) -> Tuple[bool, str]:
        with self._lock:
            if self.is_running():
                return False, "Already running"

            cfg = self._settings.get_sync_settings()
            if not cfg or not cfg.vk or not getattr(cfg.vk, "admin_token", None):
                return False, "Cannot start: VK token not configured."
            if not cfg or not cfg.telegram or not getattr(cfg.telegram, "bot_token", None):
                return False, "Cannot start: TG token not configured."

            # create infra clients via factories (may raise)
            try:
                vk_token = cfg.vk.admin_token
                tg_token = cfg.telegram.bot_token

                if not self._vk_client_factory or not self._tg_client_factory or not self._tg_publisher_factory:
                    return False, "Scheduler factories not configured."

                vk_client = self._vk_client_factory(vk_token.id, logger=self._log)
                vk_fetcher = VkFetcher(vk_client, self._log)

                tg_client = self._tg_client_factory(tg_token.id, logger=self._log)
                tg_publisher = self._tg_publisher_factory(tg_client, logger=self._log)

            except Exception as e:
                return False, f"Failed to instantiate clients: {e}"

            # start loop thread
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run_loop,
                daemon=True,
                args=(vk_fetcher, post_processor, tg_publisher,
                      log_recorder, notification_src, processed_post_repo, status_sync_service)
            )
            self._thread.start()
            self._log.info("Scheduler started")
            return True, "Started"
        
    def stop(self, join_timeout: float = 5.0) -> tuple[bool, str]:
        with self._lock:
            if not self.is_running():
                return False, "Not running"
            self._stop_event.set()
            thread = self._thread
            # wait for thread to finish
            if thread:
                thread.join(timeout=join_timeout)
            self._thread = None
            self._log.info("Stop requested")
            return True, "Stopping…"

    def is_running(self):
        return self._thread is not None and self._thread.is_alive()

    def _run_loop(self, vk_fetcher: IVkFetcher, post_processor: PostProcessor, tg_publisher: ITgPublisher,
                 log_recorder: ILogRecorder, notification_src: INotificationService, processed_post_repo: IProcessedPostRepository,
                 status_sync_service: StatusSyncService):
        while not self._stop_event.is_set():
            try:
                cfg: AppConfig = self._settings.get_sync_settings()
                if not cfg or not cfg.vk or not cfg.telegram:
                    self._log.info("Skipping cycle: config not ready")
                else:
                    orch = SyncOrchestrator(vk_fetcher, post_processor, tg_publisher,
                                            log_recorder, notification_src, processed_post_repo,
                                            status_sync_service, self._settings)
                    orch.run_cycle()

            except Exception as e:
                self._log.error("Scheduler cycle error", error=str(e))

            # ожидание с возможностью остановки
            period = getattr(cfg, "sync_period", 60) if cfg else 60
            self._stop_event.wait(timeout=period)