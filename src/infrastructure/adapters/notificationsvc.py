from typing import Optional, Mapping, Any
from domain.ports.i_notificationsvc import INotificationService
from domain.ports.i_logrecorder import ILogRecorder

class ConsoleNotificationService(INotificationService):
    def __init__(self, logger: Optional[ILogRecorder] = None):
        self.log = logger

    def notify_info(self, title: str, message: str, metadata: Optional[Mapping[str, Any]] = None) -> None:
        text = f"[INFO] {title}: {message}"
        if metadata:
            text += " | " + " ".join(f"{k}={v!r}" for k,v in metadata.items())
        if self.log:
            self.log.info(text)
        else:
            print(text)

    def notify_error(self, title: str, message: str, metadata: Optional[Mapping[str, Any]] = None) -> None:
        text = f"[ERROR] {title}: {message}"
        if metadata:
            text += " | " + " ".join(f"{k}={v!r}" for k,v in metadata.items())
        if self.log:
            self.log.error(text)
        else:
            print(text)
