from typing import Any, Mapping, Optional
import logging
from domain.ports.i_logrecorder import ILogRecorder

# Simple structured logger that implements ILogRecorder.
# It simply forwards messages to stdlib logging with key=value appended.

class ConsoleLogRecorder(ILogRecorder):
    def __init__(self, name: str = "app", level: int = logging.INFO, redact_keys: Optional[list[str]] = None):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(level)
        if not self.logger.handlers:
            # default handler to stdout
            handler = logging.StreamHandler()
            fmt = "%(asctime)s %(levelname)s %(name)s: %(message)s"
            handler.setFormatter(logging.Formatter(fmt))
            self.logger.addHandler(handler)
        self.redact_keys = set(k.lower() for k in (redact_keys or []))

    def _format_msg(self, msg: str, context: Optional[Mapping[str, Any]] = None) -> str:
        if not context:
            return msg
        parts = []
        for k, v in context.items():
            ks = str(k)
            if ks.lower() in self.redact_keys:
                parts.append(f"{ks}=<REDACTED>")
            else:
                parts.append(f"{ks}={v!r}")
        return f"{msg} | " + " ".join(parts)

    def info(self, msg: str, **context: Any) -> None:
        self.logger.info(self._format_msg(msg, context))

    def warning(self, msg: str, **context: Any) -> None:
        self.logger.warning(self._format_msg(msg, context))

    def error(self, msg: str, **context: Any) -> None:
        self.logger.error(self._format_msg(msg, context))

    def exception(self, msg: str, **context: Any) -> None:
        # logs traceback as well
        self.logger.exception(self._format_msg(msg, context))

    def debug(self, msg: str, **context: Any) -> None:
        self.logger.debug(self._format_msg(msg, context))




class FileLogRecorder(ConsoleLogRecorder):
    def __init__(self, filepath: str, name: str = "app", level: int = logging.INFO, redact_keys: Optional[list[str]] = None):
        super().__init__(name=name, level=level, redact_keys=redact_keys)
        handler = logging.FileHandler(filepath)
        fmt = "%(asctime)s %(levelname)s %(name)s: %(message)s"
        handler.setFormatter(logging.Formatter(fmt))
        # replace default handlers with file handler
        self.logger.handlers = [handler]