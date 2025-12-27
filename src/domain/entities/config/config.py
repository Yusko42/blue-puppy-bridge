from dataclasses import dataclass, asdict
from typing import List, Optional
from datetime import datetime

from ..token import Token

@dataclass
class VkConfig:
    admin_token: Token
    group_id: str
    group_name: str = ""

@dataclass
class TgChannelConfig:
    channel_id: str
    name: str = ""

@dataclass
class TgConfig:
    bot_token: Token
    channels: List[TgChannelConfig]

@dataclass
class AppConfig:
    start_time: datetime
    sync_period: int = 60
    posts_limit: int = 10
    vk: Optional[VkConfig] = None
    telegram: Optional[TgConfig] = None

    def to_dict(self):
        res = {
            "start_time": self.start_time.isoformat() if isinstance(self.start_time, datetime) else str(self.start_time),
            "sync_period": int(self.sync_period),
            "posts_limit": int(self.posts_limit),
            "vk": None,
            "telegram": None,
        }
        if self.vk:
            res["vk"] = {"admin_token": self.vk.admin_token.id, "group_id": self.vk.group_id, "group_name": self.vk.group_name}
        if self.telegram:
            res["telegram"] = {
                "bot_token": self.telegram.bot_token.id,
                "channels": [{"channel_id": c.channel_id, "name": c.name} for c in self.telegram.channels]
            }
        return res
    
    @classmethod
    def from_dict(cls, d: dict) -> "AppConfig":
        st = d.get("start_time")
        if st:
            try:
                start_time = datetime.fromisoformat(st)
            except Exception:
                start_time = datetime.now()
        else:
            start_time = datetime.now()

        sync_period = int(d.get("sync_period", 60))
        posts_limit = int(d.get("posts_limit", 5))

        vk = None
        if d.get("vk"):
            vk_d = d["vk"]
            vk = VkConfig(admin_token=Token(vk_d.get("admin_token", "")), group_id=vk_d.get("group_id", ""), group_name=vk_d.get("group_name", ""))

        tg = None
        if d.get("telegram"):
            tg_d = d["telegram"]
            channels = []
            for ch in tg_d.get("channels", []) or []:
                channels.append(TgChannelConfig(channel_id=ch.get("channel_id", ""), name=ch.get("name", "")))
            tg = TgConfig(bot_token=Token(tg_d.get("bot_token", "")), channels=channels)

        return cls(start_time=start_time, sync_period=sync_period, posts_limit=posts_limit, vk=vk, telegram=tg)