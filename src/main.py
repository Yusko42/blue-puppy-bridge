from ui.ui import *

from infrastructure.vk_client import VkClient
from infrastructure.tg_client_sync_adapter import TgClientSyncAdapterSimple
from domain.entities.token import Token


def vk_client_factory(token_str, logger=None):
    return VkClient(access_token=token_str, logger=logger)

def tg_client_factory(token_str, logger=None):
    return TgClientSyncAdapterSimple(token=token_str, logger=logger)

def tg_publisher_factory(tg_client, logger=None):
    return TgPublisher(tg_client=tg_client, logger=logger)

# ---------- paths ----------
BASE = Path(__file__).resolve().parent
CONFIG_PATH = BASE / "config.json"
LOG_PATH = BASE / "sync.log"
ICON_PATH = BASE / "meta" / "blue_dog_icon.png"
IMAGE_PATH = BASE / "meta" / "blue_dog.png"

def main():
    BASE = Path(__file__).resolve().parent
    CONFIG_PATH = BASE / "config.json"
    LOG_PATH = BASE / "sync.log"

    # logger & queue
    #log_q = queue.Queue(maxsize=1000)
    log_recorder = FileLogRecorder(filepath=str(LOG_PATH))

    # config repo & settings provider
    cfg_repo = ConfigRepository(CONFIG_PATH)
    settings_provider = SettingsProvider(cfg_repo)
    # DB + repo
    db = Database.create_session_factory("sqlite:///processed.db")
    processed_repo = ProcessedPostRepository(db.get_session)

    # services
    post_processor = PostProcessor()
    status_sync = StatusSyncService(processed_repo)

    # notification
    notify_svc = ConsoleNotificationService(logger=log_recorder)

    # scheduler with factories
    scheduler = Scheduler(
        settings_provider=settings_provider,
        log_repo=log_recorder,
        vk_client_factory=vk_client_factory,
        tg_client_factory=tg_client_factory,
        tg_publisher_factory=tg_publisher_factory
    )

    # GUI
    root = tk.Tk()
    settings_controller = SettingsController(cfg_repo)
    app = BlueDogGUI(
        root,
        cfg_repo=cfg_repo,
        scheduler=scheduler,
        settings_provider=settings_provider,
        log_recorder=log_recorder,
        vk_fetcher=None,           # GUI won't call vk_fetcher directly anymore
        post_processor=post_processor,
        tg_publisher=None,
        notify_svc=notify_svc,
        processed_repo=processed_repo,
        status_sync_service=status_sync
    )
    root.protocol("WM_DELETE_WINDOW", lambda: (scheduler.stop(), root.destroy()))
    root.mainloop()

    def on_close():
        scheduler.stop()
        #tg_client.close()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()


if __name__ == "__main__":
    main()