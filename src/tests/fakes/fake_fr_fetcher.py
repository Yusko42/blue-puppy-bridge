from typing import List, Optional
from datetime import datetime
from domain.ports.i_vkfetcher import IVkFetcher
from domain.entities.post import Post

class FakeVkFetcher(IVkFetcher):
    def __init__(self, posts: Optional[List[Post]] = None):
        self._posts = posts or []

    def fetch_posts(self, vk_group_id: str, count: int, since: Optional[datetime] = None) -> List[Post]:
        # можно применить фильтрацию по since/limit
        return self._posts[:count]