#from domain.entities.config.config import AppConfig
from infrastructure.repositories.configrepository import ConfigRepository #TODO: ЗАМЕНА НА ИНТЕРФЕЙС
from ui.controllers.settingscontroller import SettingsController

import tkinter as tk
from tkinter import ttk, messagebox, Text, END
from dataclasses import dataclass, asdict
import threading, queue, time, json
from pathlib import Path
from datetime import datetime
from typing import List

BASE = Path(__file__).resolve().parent
CONFIG_PATH = BASE / "config.json"
LOG_PATH = BASE / "sync.log"
ICON_PATH = BASE / "blue_dog.png"

# ---------- Simple token validators (stubs) ----------
# Replace these with real API calls for production.
class VkClient:
    @staticmethod
    def validate_token(token: str) -> bool:
        # simple heuristic: token must be non-empty and longer than 8 chars or contain 'vk_valid'
        if not token or len(token.strip())==0:
            return False
        t = token.strip()
        if "vk_valid" in t or len(t) > 8:
            return True
        return False

class TgClient:
    @staticmethod
    def validate_token(token: str) -> bool:
        # simple heuristic similar to VkClient
        if not token or len(token.strip())==0:
            return False
        t = token.strip()
        if "tg_valid" in t or len(t) > 8:
            return True
        return False

# ---------- Logging adapter ----------
class LogRepository:
    def __init__(self, path: Path, queue_obj: queue.Queue):
        self.path = path
        self.q = queue_obj
        # ensure file exists
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            with open(self.path, "w", encoding="utf-8") as f:
                f.write("")

    def _write(self, level: str, msg: str, **ctx):
        ts = datetime.now().isoformat(sep=' ', timespec='seconds')
        line = f"{ts} | {level} | {msg}"
        if ctx:
            try:
                extra = json.dumps(ctx, ensure_ascii=False)
            except Exception:
                extra = str(ctx)
            line = line + " | " + extra
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        # push to queue for GUI
        try:
            self.q.put_nowait({"ts": ts, "level": level, "msg": msg, "ctx": ctx})
        except queue.Full:
            pass

    def info(self, msg: str, **ctx):
        self._write("INFO", msg, **ctx)

    def error(self, msg: str, **ctx):
        self._write("ERROR", msg, **ctx)

# ---------- SettingsProvider ----------
class SettingsProvider:
    def __init__(self, cfg_repo: ConfigRepository):
        self._repo = cfg_repo
    def get_sync_settings(self):
        return self._repo.load()
       # return {"sync_period": cfg.sync_period, "vk_token": cfg.vk.token, "vk_channel": cfg.vk.group_id, "tg_token": cfg.telegram.bot_token, "tg_channels": cfg.telegram.channels or [], "posts_limit": cfg.posts_limit}

# ---------- Dummy Orchestrator (simulate work) ----------
class SyncOrchestrator:
    def __init__(self, log_repo: LogRepository):
        self._log = log_repo
    def run_cycle(self, cfg):
        # In real life this would fetch posts, process and publish them.
        # Here we simulate some work and log events.
        self._log.info("Orchestrator: starting cycle", vk=cfg.get("vk_token"), channels=cfg.get("tg_channels"))
        # simulate processing a few posts
        for i in range(min(3, cfg.get("posts_limit", 3))):
            time.sleep(2)
            self._log.info("Published post", post_index=i+1)
        self._log.info("Orchestrator: finished cycle")

# ---------- Scheduler (thread-based) ----------
class Scheduler:
    def __init__(self, settings_provider: SettingsProvider, orchestrator: SyncOrchestrator, log_repo: LogRepository):
        self._settings = settings_provider
        self._orch = orchestrator
        self._log = log_repo
        self._thread = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()

    def start(self):
        with self._lock:
            if self.is_running():
                return False, "Already running"
            # check minimal settings
            cfg = self._settings.get_sync_settings()
            # minimal requirements: vk_token, tg_token, at least one tg_channel
            if not cfg.vk or not cfg.vk.token:
                return False, "Cannot start: VK token not configured."
            if not cfg.telegram or not cfg.telegram.bot_token or not cfg.telegram.channels:
                return False, "Cannot start: TG token/channels not configured."
            # validate tokens
            vk_ok = VkClient.validate_token(cfg.vk.token)
            if not vk_ok:
                return False, "VK token invalid. Please fix settings."
            tg_ok = TgClient.validate_token(cfg.telegram.bot_token)
            if not tg_ok:
                return False, "TG token invalid. Please fix settings."

            self._stop_event.clear()
            self._thread = threading.Thread(target=self._run_loop, daemon=True)
            self._thread.start()
            self._log.info("Scheduler started")
            return True, "Started"

    def stop(self):
        with self._lock:
            if not self.is_running():
                return False, "Not running"
            self._stop_event.set()
            #if (self._thread):
            #    self._thread.join(timeout=5.0)
            self._thread = None
            self._log.info("Stop requested")
            return True, "Stopping…"

    def is_running(self):
        return self._thread is not None and self._thread.is_alive()

    def _run_loop(self):
        while not self._stop_event.is_set():
            try:
                cfg = self._settings.get_sync_settings()
                self._orch.run_cycle(cfg)
                # wait with ability to stop earlier
                period = cfg.sync_period
                # use small sleeps to react faster to stop
                for _ in range(int(period)):
                    if self._stop_event.is_set():
                        break
                    time.sleep(1)
            except Exception as e:
                self._log.error("Scheduler cycle error", error=str(e))
            finally:
                self._log.info("Scheduler fully stopped")

# ---------- GUI ----------
class BlueDogGUI:
    def __init__(self, root, cfg_repo: ConfigRepository, scheduler: Scheduler, log_repo: LogRepository):
        self.root = root
        self.cfg_repo = cfg_repo
        self.scheduler = scheduler
        self.log_repo = log_repo
        self.log_q = log_repo.q

        self.root.title("BlueDogBridge")
        root.geometry("450x250")
        root.resizable(False, False)
        #try to load icon
        try:
            img = tk.PhotoImage(file=str(Path(__file__).resolve().parent / "meta/blue_dog_icon.png"))
            root.tk.call('wm', 'iconphoto', root._w, img)
        except Exception:
            pass

        # main frame
        frm = ttk.Frame(root, padding=10)
        frm.grid(sticky="nsew")

        # left: image + title
        left = ttk.Frame(frm)
        left.grid(column=0, row=0, rowspan=4, sticky="nw", padx=(0,10))
        # try to load image
        try:
            self.icon_img = tk.PhotoImage(file=str(Path(__file__).resolve().parent / "meta/blue_dog.png"))
            lbl_img = ttk.Label(left, image=self.icon_img, background="black")
            lbl_img.grid(column=0, row=0)
        except Exception:
            lbl_img = ttk.Label(left, text="[icon]")
            lbl_img.grid(column=0, row=0)
        ttk.Label(left, text="BlueDogBridge", font=("Gillroy", 14, "bold")).grid(column=0, row=1, pady=(6,0),)

        # right: controls
        right = ttk.Frame(frm)
        right.grid(column=1, row=0, sticky="nw")

        # status
        self.btn_start = ttk.Button(right, text="Start sync", command=self.on_start)
        self.btn_start.grid(column=0, row=0, pady=(6,0))
        self.btn_stop = ttk.Button(right, text="Stop sync", command=self.on_stop)
        self.btn_stop.grid(column=2, row=0, pady=(6,0))

        self.btn_settings = ttk.Button(right, text="Settings", command=self.on_settings)
        self.btn_settings.grid(column=0, row=1, pady=(6,0))
        self.btn_open_log = ttk.Button(right, text="Open Log", command=self.on_open_log)
        self.btn_open_log.grid(column=0, row=2, pady=(6,0))

        # Text info
        status_frame = ttk.Frame(frm)
        status_frame.grid(column=1, row=1, sticky="nw")

        self.status_var = tk.StringVar(value="Stopped")
        ttk.Label(status_frame, text="Status:").grid(column=0, row=0, sticky="w", pady=(18,0))
        ttk.Label(status_frame, textvariable=self.status_var).grid(column=1, row=0, sticky="w", pady=(18,0))

        self.last_action_var = tk.StringVar(value="Ready")
        ttk.Label(status_frame, text="Last info:").grid(column=0, row=1, sticky="w")
        ttk.Label(status_frame, textvariable=self.last_action_var).grid(column=1, row=1, sticky="w")

        # start polling log queue
        self.root.after(300, self._poll_logs)

    def on_start(self):
        ok, msg = self.scheduler.start()
        if not ok:
            messagebox.showwarning("Cannot start", msg)
        else:
            self.status_var.set("Running")
            self.last_action_var.set("Scheduler started")

    def on_stop(self):
        ok, msg = self.scheduler.stop()
        if not ok:
            messagebox.showinfo("Info", msg)
        else:
            self.status_var.set("Stopped")
            self.last_action_var.set("Scheduler stopped")

    def on_settings(self):
        controller = SettingsController(self.cfg_repo)
        # load current config
        cfg = self.cfg_repo.load()  # returns AppConfig

        # create modal window
        win = tk.Toplevel(self.root)
        win.title("Settings")
        win.transient(self.root)
        win.grab_set()  # modal
        win.resizable(False, False)
        padx = 8
        pady = 6

        # VK token and group
        ttk.Label(win, text="VK token:").grid(column=0, row=0, sticky="w", padx=padx, pady=pady)
        vk_token_ent = ttk.Entry(win, width=50)
        vk_token_ent.grid(column=1, row=0, padx=padx, pady=pady)
        vk_token_ent.insert(0, cfg.vk.token if (cfg.vk and cfg.vk.token) else "")

        ttk.Label(win, text="VK group id/domain:").grid(column=0, row=1, sticky="w", padx=padx, pady=pady)
        vk_group_ent = ttk.Entry(win, width=50)
        vk_group_ent.grid(column=1, row=1, padx=padx, pady=pady)
        vk_group_ent.insert(0, cfg.vk.group_id if (cfg.vk and cfg.vk.group_id) else "")

        # TG bot token
        ttk.Label(win, text="TG bot token:").grid(column=0, row=2, sticky="w", padx=padx, pady=pady)
        tg_token_ent = ttk.Entry(win, width=50)
        tg_token_ent.grid(column=1, row=2, padx=padx, pady=pady)
        tg_token_ent.insert(0, cfg.telegram.bot_token if (cfg.telegram and cfg.telegram.bot_token) else "")

        # TG channels (multi-line); one per line: id:name
        ttk.Label(win, text="TG channels (one per line, id:name):").grid(column=0, row=3, sticky="nw", padx=padx, pady=pady)
        channels_txt = Text(win, width=48, height=6)
        channels_txt.grid(column=1, row=3, padx=padx, pady=pady)
        if cfg.telegram and cfg.telegram.channels:
            for ch in cfg.telegram.channels:
                # write as "id:name" (name may be empty)
                channels_txt.insert(END, f"{ch.id}:{ch.name}\n")

        # sync period
        ttk.Label(win, text="Sync period (sec):").grid(column=0, row=4, sticky="w", padx=padx, pady=pady)
        period_ent = ttk.Entry(win, width=12)
        period_ent.grid(column=1, row=4, sticky="w", padx=padx, pady=pady)
        period_ent.insert(0, str(cfg.sync_period if cfg and getattr(cfg, "sync_period", None) is not None else 60))

        # message label for feedback
        msg_var = tk.StringVar(value="")
        ttk.Label(win, textvariable=msg_var, foreground="red").grid(column=0, row=5, columnspan=2, padx=padx, pady=(0,6))

        # handlers
        def _parse_channels(text: str):
            out = []
            for line in text.splitlines():
                line = line.strip()
                if not line:
                    continue
                if ":" in line:
                    cid, name = line.split(":", 1)
                    out.append((cid.strip(), name.strip()))
                else:
                    out.append((line.strip(), ""))
            return out

        def on_save():
            # gather values
            vk_token = vk_token_ent.get().strip()
            vk_group = vk_group_ent.get().strip()
            tg_token = tg_token_ent.get().strip()
            channels_raw = channels_txt.get("1.0", END)
            try:
                period = int(period_ent.get().strip())
                if period <= 0:
                    raise ValueError
            except Exception:
                messagebox.showerror("Invalid value", "Sync period must be a positive integer")
                return

            channels = _parse_channels(channels_raw)

            # update config via controller (it persists)
            controller.update_vk(token=vk_token, group_id=vk_group)
            controller.update_tg(bot_token=tg_token, channels=channels)
            controller.update_sync_period(period)

            # validate tokens now (controller.validate_tokens returns (ok, msg))
            ok, vmsg = controller.validate_tokens()
            if not ok:
                # user must fix tokens; do not close window
                msg_var.set(vmsg)
                messagebox.showerror("Token validation failed", vmsg)
                return

            # all good — save done already by controller, update GUI state and close
            self.last_action_var.set("Settings saved")
            messagebox.showinfo("Saved", "Settings saved and tokens validated")
            win.grab_release()
            win.destroy()

        def on_cancel():
            win.grab_release()
            win.destroy()

        # buttons
        btn_frame = ttk.Frame(win)
        btn_frame.grid(column=0, row=6, columnspan=2, pady=(6,10))
        ttk.Button(btn_frame, text="Save", command=on_save).grid(column=0, row=0, padx=(0,6))
        ttk.Button(btn_frame, text="Cancel", command=on_cancel).grid(column=1, row=0)

        # center modal over parent
        self.root.update_idletasks()
        x = self.root.winfo_rootx()
        y = self.root.winfo_rooty()
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        win.geometry(f"+{x + w//4}+{y + h//4}")

        # focus
        vk_token_ent.focus_set()
        win.wait_window()  # wait until closed (keeps GUI responsive)

    def on_open_log(self):
        LogWindow(self.root, self.log_q, LOG_PATH)

    def _poll_logs(self):
        try:
            while True:
                item = self.log_q.get_nowait()
                msg = f"{item['ts']} | {item['level']} | {item['msg']}"
                if item.get("ctx"):
                    try:
                        extra = json.dumps(item["ctx"], ensure_ascii=False)
                    except Exception:
                        extra = str(item["ctx"])
                    msg = msg + " | " + extra
                # update last action and optionally show popup for errors
                self.last_action_var.set(item['msg'])
                if item['level'] == "ERROR":
                    messagebox.showerror("Error", item['msg'])
        except queue.Empty:
            pass
        self.root.after(300, self._poll_logs)

# ---------- Log Window ----------
class LogWindow:
    def __init__(self, parent, q: queue.Queue, log_path: Path):
        self.win = tk.Toplevel(parent)
        self.win.title("Log")
        self.q = q
        self.log_path = log_path

        # resize
        self.win.grid_rowconfigure(0, weight=1)
        self.win.grid_columnconfigure(0, weight=1)

        try:
            img = tk.PhotoImage(file=str(Path(__file__).resolve().parent / "meta/blue_dog_icon.png"))
            self.win.tk.call('wm', 'iconphoto', self.win, img)
        except Exception:
            pass

        self.txt = tk.Text(self.win, width=100, height=30)
        self.txt.grid(column=0, row=0)
        # load last 200 lines from file
        try:
            with open(self.log_path, "r", encoding="utf-8") as f:
                lines = f.readlines()[-200:]
            for ln in lines:
                self.txt.insert(tk.END, ln)
        except Exception:
            pass
        self._poll()

    def _poll(self):
        try:
            while True:
                item = self.q.get_nowait()
                line = f"{item['ts']} | {item['level']} | {item['msg']}"
                if item.get("ctx"):
                    try:
                        extra = json.dumps(item['ctx'], ensure_ascii=False)
                    except Exception:
                        extra = str(item['ctx'])
                    line = line + " | " + extra
                self.txt.insert(tk.END, line + "\\n")
                self.txt.see(tk.END)
        except queue.Empty:
            pass
        self.win.after(300, self._poll)

# ---------- wiring & run ----------
def main():
    cfg_repo = ConfigRepository(CONFIG_PATH)
    log_q = queue.Queue(maxsize=1000)
    log_repo = LogRepository(LOG_PATH, log_q)
    settings_provider = SettingsProvider(cfg_repo)
    orchestrator = SyncOrchestrator(log_repo)
    scheduler = Scheduler(settings_provider, orchestrator, log_repo)

    root = tk.Tk(baseName="BluePuppyBridge")
    app = BlueDogGUI(root, cfg_repo, scheduler, log_repo)
    root.mainloop()

if __name__ == "__main__":
    main()
