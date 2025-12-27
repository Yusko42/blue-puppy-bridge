from domain.ports.i_vkfetcher import IVkFetcher
from domain.ports.i_logrecorder import ILogRecorder
from domain.ports.clients.vk_iface import IVkClient

from domain.entities.post import Post
from domain.entities.attachment import Attachment
from domain.entities.enum_source import AttachmentType

from typing import Optional, List
from datetime import datetime, timezone, timedelta

import json
from ..exceptions import VkApiError, VkConnectionError, VkResponseError

def _to_aware_utc(dt: datetime) -> datetime:
    return dt.astimezone(timezone.utc)

class VkFetcher(IVkFetcher):
    DEFAULT_POST_COUNT = 10
    PRIORITY_ORDER = ['w', 'z', 'y', 'x', 'r', 'q', 'p', 'o', 'm', 's', 'base']

    def __init__(self, vk_client: IVkClient, logger: Optional[ILogRecorder] = None):
        self.vk_client: IVkClient = vk_client
        self.log = logger

    def fetch_posts(self, vk_group_id: str, limit: int = DEFAULT_POST_COUNT, since: Optional[datetime] = None) -> List[Post]:
        try:
            raw_posts = self.vk_client.get_posts_from_vk(vk_group_id, limit)
            if self.log:
                self.log.info("Fetched posts", vk_group_id=vk_group_id, count=len(raw_posts))

        except (VkApiError, VkResponseError, VkConnectionError, json.JSONDecodeError) as e:
            if self.log:
                self.log.exception("VK fetch failed", error=str(e), vk_group_id=vk_group_id)
            raise
        except Exception as e:
            if self.log:
                self.log.warning("Unexpected error when fetching VK posts", error=str(e), vk_group_id=vk_group_id)
            raise

        # Создаём массив отдельных постов
        posts: List[Post] = []
        for item in raw_posts:
            post = self._convert_raw_post(item)
            if not post:
                continue
                        
            local_now = datetime.now().astimezone()   # локальное aware-время
            since = local_now.astimezone(timezone.utc)  

            since = datetime.now(timezone.utc) - timedelta(hours=2)
            if since is not None and  _to_aware_utc(post.created_at) < _to_aware_utc(since):
                # пост старее порога — пропускаем
                print(f"Last time: {_to_aware_utc(since):}, {since}")
                print("NOT PASSED:", _to_aware_utc(post.created_at))
                continue
            print(f"\n")
            posts.append(post)
        return posts
    
    def _convert_raw_post(self, raw: dict) -> Optional[Post]:
        try:
            post_id = raw.get("id")
            vk_group_id = raw.get("owner_id")
            created_ts = raw.get("date")

            if post_id is None or vk_group_id is None or created_ts is None:
                if self.log:
                    self.log.warning("Raw post missing required fields", raw=raw)
                return None

            text = raw.get("text", "") or ""
            created_at = datetime.fromtimestamp(int(created_ts), tz=timezone.utc)
            
            attachments_raw_arr = raw.get("attachments", []) or []
            attachments: List[Attachment] = self._extract_attachments(attachments_raw_arr)
            
            return Post(
                post_id=str(post_id),
                vk_group_id=str(vk_group_id),
                created_at=created_at,
                text=text,
                attachments=attachments
            )
        except (KeyError, ValueError, TypeError) as e:
            if self.log:
                self.log.warning("Failed to convert raw post", raw=raw, error=str(e))
            return None
        
    def _extract_attachments(self, attachments_raw: List[dict]) -> List[Attachment]:
        attachments: List[Attachment] = []

        for a in attachments_raw:
            attachment = self._convert_attachment(a)
            if attachment:
                attachments.append(attachment)
        
        return attachments

    # Support only for PHOTO, VIDEO, DOC, LINK, and POLL. Attachments with other types shall be discarded
    def _convert_attachment(self, raw: dict) -> Optional[Attachment]:
        try:
            type_raw = raw.get("type")
            if not type:
                return None
            
            type_str = type_raw.value if isinstance(type_raw, AttachmentType) else str(type_raw)

            # try to map to enum; if unknown - skip
            try:
                type_enum = AttachmentType(type_str)
            except ValueError:
                if self.log:
                    self.log.debug("Unsupported attachment type", type=type_str)
                return None

            meta = None
            url = None

            if type_enum == AttachmentType.PHOTO:
                meta = raw.get("photo") or {}
                url = self._get_photo_url(raw)
            elif type_enum == AttachmentType.VIDEO:
                meta = raw.get("video") or {}
                url = self._get_video_url(raw)
                print(url)
            elif type_enum == AttachmentType.DOC:
                meta = raw.get("doc") or {}
                size = meta.get("size")
                try:
                    if size is not None and int(size) > 50_000_000:
                        if self.log:
                                self.log.info("Document skipped due to size > 50MB", size=size)
                        return None
                except (TypeError, ValueError):
                    # ignore and try to process
                    pass
                url = self._get_doc_url(raw)
            elif type_enum == AttachmentType.LINK:
                meta = raw.get("link")
                url = self._get_link_url(raw)
            elif type_enum == AttachmentType.POLL:
                meta = raw.get("poll")
                url = None
            else:
                return None
                        
            if url or meta:
                return Attachment(type=type_enum, url=url, meta=meta)
        
        except Exception as e:
            if self.log:
                self.log.exception("Failed to convert attachment", raw=raw, error=str(e))
            else:
                # silent fail
                pass
        return None

    def _get_photo_url(self, attachment: dict) -> Optional[str]:
        photo = attachment.get("photo") or {}
        if not photo:
            return None
        
        sizes = photo.get("sizes", [])
        if not sizes:
            return None

        # Словарь из имеющихся типов 
        available_sizes = {item["type"]: item for item in sizes if "type" in item and "url" in item}

        for type in self.PRIORITY_ORDER:
            if type in available_sizes:
                return available_sizes[type]["url"]

        # Если вдруг ничего не нашлось из списка
        for item in sizes:
            if item.get("url"):
                return item.get("url")
        return None
            
    def _get_video_url(self, attachment: dict):
        video = attachment.get("video")
        if not video:
            return None
        
        owner_id = video.get("owner_id")
        video_id = video.get("id")
        print(video_id)
        
        if owner_id is None or video_id is None:
            return None
        try:
            return self.vk_client.get_video_from_vk(owner_id, video_id, None)
        except Exception as e:
            if self.log:
                self.log.exception("Failed to get video url via client", video=video, error=str(e))
            return None
    
    def _get_doc_url(self, attachment: dict) -> Optional[str]:
        doc = attachment.get("doc")
        return doc.get("url") if doc else None

    def _get_link_url(self, attachment: dict) -> Optional[str]:
        link = attachment.get("link")
        return link.get("url") if link else None