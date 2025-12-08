from domain.ports.i_vkfetcher import IVkFetcher
from domain.entities.post import Post
from domain.entities.attachment import Attachment
from domain.entities.enum_source import AttachmentType

from domain.vk_iface import IVkClient

from typing import Union, Optional, List
from datetime import datetime

import requests
import json
from exceptions import VkApiError, VkConnectionError, VkResponseError
import logger

class VkFetcher(IVkFetcher):
    DEFAULT_POST_COUNT = 10
    PRIORITY_ORDER = ['w', 'z', 'y', 'x', 'r', 'q', 'p', 'o', 'm', 's', 'base']

    def __init__(self, vk_client: IVkClient):
        self.vk_client: IVkClient = vk_client

    def fetch_posts(self, domain: str, count: int = DEFAULT_POST_COUNT) -> List[Post]:
        try:
            raw_posts = self.vk_client.get_posts_from_vk(domain, count)
            logger.info(f"Fetched {len(raw_posts)} posts from {domain}")

        except VkApiError as e:
            logger.error(f"VK API error for domain {domain}: {e}")
            raise
        except VkResponseError as e:
            logger.warning(f"Unexpected VK response format for {domain}")
            raise
        except VkConnectionError as e:
            logger.error(f"Network error for domain {domain}: {e}")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"JSON parse error for domain {domain}: {e}")
            raise
        except Exception as e:
            logger.warning(f"Failed to fetch posts: {e}")
            raise

        # Создаём массив отдельных постов
        posts = []
        for item in raw_posts:
            post = self._convert_raw_post(item)
            if post:
                posts.append(post)
        return posts
    
    def _convert_raw_post(self, raw: dict) -> Union[Post, None]:
        try:
            post_id = raw.get("id")
            vk_group_id = raw.get("owner_id")
            created_at = raw.get("date")

            if post_id is None:
                logger.warning("Post missing 'id'. Post has been discarded.")
                return None
            if vk_group_id is None:
                logger.warning(f"Post missing 'owner_id'. Post {post_id} has been discarded.")
                return None
            if created_at is None:
                logger.warning(f"Post missing 'date'. Post {post_id} has been discarded.")
                return None

            text = raw.get("text", "")
            
            attachments_raw_arr = raw.get("attachments", [])
            attachments: List[Attachment] = self._extract_attachments(attachments_raw_arr)
            
            return Post(
                post_id=str(post_id),
                vk_group_id=str(vk_group_id),
                created_at=datetime.fromtimestamp(int(created_at)),
                text=text,
                attachments=attachments
            )
        except (KeyError, ValueError, TypeError) as e:
            logger.warning(f"Failed to convert post {raw.get('id', 'unknown')}: {e}")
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
            type = raw.get("type")
            if not type:
                return None
            url = None
            meta = None

            if type == AttachmentType.PHOTO:
                url = self._get_photo_url(raw)
                meta = raw.get("photo")
            elif type == AttachmentType.VIDEO:
                url = self._get_video_url(raw)
                meta = raw.get("video")
            elif type == AttachmentType.DOC:
                if raw["size"] > 50000000:
                    logger.info(
                        f"The document was skipped due to its size exceeding the 50MB limit: {raw['size']}.")
                    return None

                url = self._get_doc_url(raw)
                meta = raw.get("doc")
            elif type == AttachmentType.LINK:
                url = self._get_link_url(raw)
                meta = raw.get("link")
            elif type == AttachmentType.POLL:
                meta = raw.get("poll")
            else:
                logger.debug(f"Unsupported attachment type: {type}.") # For other types
                return None
                        
            if url or meta:
                return Attachment(type, url, meta)
        
        except Exception as e:
            logger.warning(f"Failed to process attachment: {e}.")
        return None

    def _get_photo_url(self, attachment: dict) -> Optional[str]:
        photo = attachment.get("photo")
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
            if "url" in item:
                return item["url"]
        return None
            
    def _get_video_url(self, attachment: dict):
        try:
            video = attachment.get("video")
            if not video:
                return None
            
            owner_id = video.get("owner_id")
            video_id = video.get("id")
            
            if owner_id is None or video_id is None:
                return None
            
            return self.vk_client.get_video_from_vk(owner_id, video_id, None)
            
        except Exception as e:
            logger.warning(f"Failed to get video URL: {e}")
            return None
    
    def _get_doc_url(self, attachment: dict) -> Optional[str]:
        doc = attachment.get("doc")
        return doc.get("url") if doc else None

    def _get_link_url(self, attachment: dict) -> Optional[str]:
        link = attachment.get("link")
        return link.get("url") if link else None