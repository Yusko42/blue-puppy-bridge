from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox, Text, END
from typing import Optional
import time

# ---------- application ----------
from application.scheduler import Scheduler
from application.settingsprovider import SettingsProvider

# ---------- domain ports ----------
from domain.ports.i_vkfetcher import IVkFetcher
from domain.ports.i_tgpublisher import ITgPublisher
from domain.ports.i_notificationsvc import INotificationService
from domain.ports.i_logrecorder import ILogRecorder
from domain.ports.i_processedpostrepo import IProcessedPostRepository
from domain.ports.i_settingsprovider import ISettingsProvider

# ---------- ui controllers ----------
from ui.controllers.settingscontroller import SettingsController

# ---------- infra (composition root only) ----------
from infrastructure.repositories.configrepository import ConfigRepository
from infrastructure.adapters.logrecorder import FileLogRecorder
from infrastructure.adapters.notificationsvc import ConsoleNotificationService
from infrastructure.adapters.vkfetcher import VkFetcher
from infrastructure.adapters.tgpublisher import TgPublisher
from infrastructure.tg_client_sync_adapter import TgClientSyncAdapterSimple
from infrastructure.vk_client import VkClient
from infrastructure.adapters.db.database import Database
from infrastructure.adapters.db.processedpostrepo import ProcessedPostRepository

from application.postprocessor import PostProcessor
from application.statussyncservice import StatusSyncService

# ---------- paths ----------
BASE = Path(__file__).resolve().parent
CONFIG_PATH = BASE / "config.json"
LOG_PATH = BASE / "sync.log"
ICON_PATH = BASE / "meta" / "blue_dog_icon.png"
IMAGE_PATH = BASE / "meta" / "blue_dog.png"


# ==========================================================
# GUI
# ==========================================================

class BlueDogGUI:
    def __init__(
        self,
        root: tk.Tk,
        *,
        cfg_repo: ConfigRepository,
        scheduler: Scheduler,
        settings_provider: ISettingsProvider,
        log_recorder: ILogRecorder,
        vk_fetcher: IVkFetcher | None,
        post_processor: PostProcessor,
        tg_publisher: ITgPublisher | None,
        notify_svc: INotificationService,
        processed_repo: IProcessedPostRepository,
        status_sync_service: StatusSyncService,
    ):
        self.root = root
        self.cfg_repo = cfg_repo
        self.scheduler = scheduler
        self.settings_provider = settings_provider
        self.log_recorder = log_recorder
        self.vk_fetcher = vk_fetcher
        self.post_processor = post_processor
        self.tg_publisher = tg_publisher
        self.notify_svc = notify_svc
        self.processed_repo = processed_repo
        self.status_sync_service = status_sync_service

        self.log_q: Optional[queue.Queue] = getattr(log_recorder, "q", None)

        self._build_ui()
        self.root.after(300, self._poll_logs)

    # ------------------------------------------------------
    # UI construction
    # ------------------------------------------------------

    def _build_ui(self):
        self.root.title("BlueDogBridge")
        self.root.geometry("460x260")
        self.root.resizable(False, False)

        try:
            img = tk.PhotoImage(file=str(ICON_PATH))
            self.root.tk.call("wm", "iconphoto", self.root, img)
        except Exception:
            pass

        main = ttk.Frame(self.root, padding=10)
        main.grid(sticky="nsew")

        # Left panel (image + title)
        left = ttk.Frame(main)
        left.grid(column=0, row=0, rowspan=4, sticky="nw", padx=(0, 12))

        try:
            self.icon_img = tk.PhotoImage(file=str(IMAGE_PATH))
            ttk.Label(left, image=self.icon_img).grid(column=0, row=0)
        except Exception:
            ttk.Label(left, text="[icon]").grid(column=0, row=0)

        ttk.Label(
            left,
            text="BlueDogBridge",
            font=("Segoe UI", 14, "bold")
        ).grid(column=0, row=1, pady=(6, 0))

        # Right panel (controls)
        right = ttk.Frame(main)
        right.grid(column=1, row=0, sticky="nw")

        ttk.Button(right, text="Start sync", command=self.on_start).grid(column=0, row=0, pady=(4, 0))
        ttk.Button(right, text="Stop sync", command=self.on_stop).grid(column=1, row=0, pady=(4, 0), padx=(6, 0))

        ttk.Button(right, text="Settings", command=self.on_settings).grid(column=0, row=1, pady=(6, 0))
        ttk.Button(right, text="Open log", command=self.on_open_log).grid(column=0, row=2, pady=(6, 0))

        # Status
        status = ttk.Frame(main)
        status.grid(column=1, row=1, sticky="nw", pady=(12, 0))

        self.status_var = tk.StringVar(value="Stopped")
        self.last_info_var = tk.StringVar(value="Ready")

        ttk.Label(status, text="Status:").grid(column=0, row=0, sticky="w")
        ttk.Label(status, textvariable=self.status_var).grid(column=1, row=0, sticky="w")

        ttk.Label(status, text="Last info:").grid(column=0, row=1, sticky="w")
        ttk.Label(status, textvariable=self.last_info_var).grid(column=1, row=1, sticky="w")

    # ------------------------------------------------------
    # Actions
    # ------------------------------------------------------'

    def on_start(self):
        ok, msg = self.scheduler.start(
            #self.vk_fetcher,
            self.post_processor,
            #self.tg_publisher,
            self.log_recorder,
            self.notify_svc,
            self.processed_repo,
            self.status_sync_service,
        )

        if not ok:
            messagebox.showwarning("Cannot start", msg)
            return

        self.status_var.set("Running")
        self.last_info_var.set("Scheduler started")

    def on_stop(self):
        ok, msg = self.scheduler.stop()
        if not ok:
            messagebox.showinfo("Info", msg)
            return

        self.status_var.set("Stopped")
        self.last_info_var.set("Scheduler stopped")

    def on_settings(self):
        controller = SettingsController(self.cfg_repo)

        win = tk.Toplevel(self.root)
        win.title("Settings")
        win.transient(self.root)
        win.grab_set()
        win.resizable(False, False)

        cfg = self.settings_provider.get_sync_settings()

        padx, pady = 8, 6

        ttk.Label(win, text="VK token:").grid(column=0, row=0, sticky="w", padx=padx, pady=pady)
        vk_token = ttk.Entry(win, width=50)
        vk_token.grid(column=1, row=0, padx=padx, pady=pady)
        vk_token.insert(0, cfg.vk.admin_token.id if cfg.vk else "")

        ttk.Label(win, text="VK group:").grid(column=0, row=1, sticky="w", padx=padx, pady=pady)
        vk_group = ttk.Entry(win, width=50)
        vk_group.grid(column=1, row=1, padx=padx, pady=pady)
        vk_group.insert(0, cfg.vk.group_id if cfg.vk else "")

        ttk.Label(win, text="TG bot token:").grid(column=0, row=2, sticky="w", padx=padx, pady=pady)
        tg_token = ttk.Entry(win, width=50)
        tg_token.grid(column=1, row=2, padx=padx, pady=pady)
        tg_token.insert(0, cfg.telegram.bot_token.id if cfg.telegram else "")

        ttk.Label(win, text="TG channels (id:name):").grid(column=0, row=3, sticky="nw", padx=padx, pady=pady)
        channels_txt = Text(win, width=48, height=5)
        channels_txt.grid(column=1, row=3, padx=padx, pady=pady)

        if cfg.telegram:
            for ch in cfg.telegram.channels:
                channels_txt.insert(END, f"{ch.channel_id}:{ch.name}\n")

        msg_var = tk.StringVar()
        ttk.Label(win, textvariable=msg_var, foreground="red").grid(
            column=0, row=4, columnspan=2, padx=padx
        )

        def save_and_validate():
            controller.update_vk(
                token=vk_token.get().strip(),
                group_id=vk_group.get().strip(),
            )
            controller.update_tg(
                bot_token=tg_token.get().strip(),
                channels=[
                    tuple(line.split(":", 1)) if ":" in line else (line.strip(), "")
                    for line in channels_txt.get("1.0", END).splitlines()
                    if line.strip()
                ],
            )

            def validate():
                ok, msg = controller.validate_tokens()
                self.root.after(0, lambda: on_validate_done(ok, msg))

            threading.Thread(target=validate, daemon=True).start()

        def on_validate_done(ok: bool, msg: str):
            if not ok:
                msg_var.set(msg)
                messagebox.showerror("Validation failed", msg)
                return
            # внутри on_validate_done(ok, msg)
            if ok:
                # settings saved
                if self.scheduler.is_running():
                    # ask user to restart scheduler to apply new tokens
                    if messagebox.askyesno("Restart required", "Settings changed. Restart scheduler now to apply new tokens?"):
                        self.scheduler.stop()
                        # small delay to ensure resources freed
                        time.sleep(0.2)
                        # start with current services (post_processor etc.)
                        ok2, msg2 = self.scheduler.start(
                            post_processor=self.post_processor,
                            log_recorder=self.log_recorder,
                            notification_src=self.notify_svc,
                            processed_post_repo=self.processed_repo,
                            status_sync_service=self.status_sync_service
                        )
                        if not ok2:
                            messagebox.showerror("Restart failed", msg2)
                        else:
                            self.status_var.set("Running")

            self.last_info_var.set("Settings saved")
            win.destroy()

        btns = ttk.Frame(win)
        btns.grid(column=0, row=5, columnspan=2, pady=(6, 10))
        ttk.Button(btns, text="Save", command=save_and_validate).grid(column=0, row=0, padx=(0, 6))
        ttk.Button(btns, text="Cancel", command=win.destroy).grid(column=1, row=0)

    def on_open_log(self):
        LogWindow(self.root, self.log_q, LOG_PATH)

    # ------------------------------------------------------
    # Logs polling
    # ------------------------------------------------------

    def _poll_logs(self):
        if not self.log_q:
            return

        try:
            while True:
                item = self.log_q.get_nowait()
                self.last_info_var.set(item["msg"])
                if item["level"] == "ERROR":
                    messagebox.showerror("Error", item["msg"])
        except queue.Empty:
            pass

        self.root.after(300, self._poll_logs)


# ==========================================================
# Log window
# ==========================================================

class LogWindow:
    def __init__(self, parent, q: queue.Queue, log_path: Path):
        self.win = tk.Toplevel(parent)
        self.win.title("Log")

        self.q = q
        self.text = tk.Text(self.win, width=100, height=30)
        self.text.pack(fill="both", expand=True)

        try:
            with open(log_path, "r", encoding="utf-8") as f:
                for line in f.readlines()[-200:]:
                    self.text.insert(END, line)
        except Exception:
            pass

        self._poll()

    def _poll(self):
        try:
            while True:
                item = self.q.get_nowait()
                self.text.insert(END, f"{item['ts']} | {item['level']} | {item['msg']}\n")
                self.text.see(END)
        except queue.Empty:
            pass

        self.win.after(300, self._poll)