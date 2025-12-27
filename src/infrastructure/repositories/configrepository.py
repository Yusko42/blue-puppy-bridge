import json
import os
from pathlib import Path

from domain.entities.config.config import *
from domain.ports.repositories.i_configrepository import IConfigRepository

from dataclasses import asdict

from datetime import timezone

class ConfigRepository(IConfigRepository):
    def __init__(self, path: Path):
        self._path = path
         # ensure file exists with an empty default config
        if not self._path.exists():
            cfg = AppConfig(start_time=datetime.now(timezone.utc))
            self.save(cfg)

    def load(self) -> AppConfig:
        if not self._path.exists():
            raise FileNotFoundError("Config file not found")

        with open(self._path, "r", encoding="utf-8") as f:
            data = json.load(f)

        return AppConfig.from_dict(data)

    def save(self, config: AppConfig) -> None:
        tmp = self._path.with_suffix(self._path.suffix + ".tmp")
        data = config.to_dict()
        # atomic write
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(self._path)