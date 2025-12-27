from domain.entities.post import Post

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional, List

class IVkFetcher(ABC):
    @abstractmethod
    def fetch_posts(self, vk_group_id: str, limit: int = 10, since: Optional[datetime] = None) -> List[Post]:
        """Возвращает новые посты из группы; должен возвращать объекты Post."""
        raise NotImplementedError