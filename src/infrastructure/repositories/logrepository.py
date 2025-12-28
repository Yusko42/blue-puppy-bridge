# NOTE: неактуально, пока что вся логика доступа к логу - в adapters.logrecorder

"""from domain.ports.repositories.i_logrepository import ILogRepository
import logging
import json

class LoggingLogRepository(ILogRepository):
    def __init__(self, logger: logging.Logger):
        self._logger = logger

    def info(self, msg: str, **context):
        self._logger.info(self._format(msg, context))

    def warning(self, msg: str, **context):
        self._logger.warning(self._format(msg, context))

    def error(self, msg: str, **context):
        self._logger.error(self._format(msg, context))

    def debug(self, msg: str, **context):
        self._logger.debug(self._format(msg, context))

    def _format(self, msg: str, context: dict) -> str:
        if not context:
            return msg
        return f"{msg} | {json.dumps(context, ensure_ascii=False)}"

from pathlib import Path
from datetime import datetime
import queue, json

class LogRepository(ILogRepository):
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
        self._write("ERROR", msg, **ctx)"""