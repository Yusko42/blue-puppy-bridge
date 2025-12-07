from core.syncorchestrator import SyncOrchestrator
from adapters.settingsprovider import SettingsProvider

from datetime import datetime

class Scheduler:
    def __init__(self, start_time: datetime, settings_provider: SettingsProvider):
        # TODO & NOTE: ОТСЮДА в оркестратор попадают реализации классов
        self._orchestrator = SyncOrchestrator()
        self._settings_provider = settings_provider
        self._start_time = start_time
        self._current_time = datetime.now()

    #TODO: обновление времени и проч?...
    def _get_period(self):
        return self._settings_provider.get_period

    def _update_time(self):
        self._current_time = datetime.now()

    def start_cycle(self):
        self._update_time()
        if (abs(self._current_time - self._start_time) > self._get_period):
            self._orchestrator.run_cycle()
        self._start_time = datetime.now()
        self._update_time()