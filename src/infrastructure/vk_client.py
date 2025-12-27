from domain.ports.clients.vk_iface import IVkClient
from domain.ports.i_logrecorder import ILogRecorder

from typing import Optional
from . import exceptions
import requests
import vk_api
import json

class VkClient(IVkClient):
    # Если бросается исключение, то не инстанцируется VkClient -> Надо вводить токен заново.
    @staticmethod
    def validate_token(access_token: str) -> bool:
        try:
            vk_session = vk_api.VkApi(token=access_token)
            vk = vk_session.get_api()
            vk.users.get()
            return True
        except vk_api.VkApiError as e:
            if 'invalid access_token' in str(e).lower():
                return False
            raise
        except Exception:
            raise

    @classmethod
    def create_validated(cls, access_token: str, logger: Optional[ILogRecorder] = None) -> 'VkClient':
        if not cls.validate_token(access_token):
            raise ValueError("Invalid VK token")
        return cls(access_token, logger)

    def __init__(self, access_token: str, logger: Optional[ILogRecorder] = None):
        self._vk_session = vk_api.VkApi(token=access_token)
        self._vk = self._vk_session.get_api()
        self._vk_api_version = '5.199'  #Актуально на момент разработки     
        self.log = logger

    def get_posts_from_vk(self, vk_domain: str, count: int):
        try:
            data = self._vk.wall.get(
                domain=vk_domain, 
                count=count, 
                v=self._vk_api_version
                ) 

            if not isinstance(data, dict):
                if self.log:
                    self.log.error("Unexpected VK API response type", type=type(data))
                return []
            
            err = data.get("error")
            if err:
                raise exceptions.VkApiError(err.get("error_code"), err.get("error_msg"))
            items = data.get("items") or data.get("response", {}).get("items") or []
            return items

            #if "response" in data:
            #    items = data.get("response", {}).get("items") or []
            #    return items
            #elif "error" in data:
            #    error = data["error"]
            #    raise exceptions.VkApiError(error["error_code"], error["error_msg"])
            #else:
            #    raise exceptions.VkResponseError("Unexpected response format")
        except vk_api.VkApiError as e:
            raise
        except exceptions.VkApiError as e:
            raise
        except Exception as e:
            # network errors etc
            raise exceptions.VkConnectionError(str(e))
    
    def _get_highest_quality_video(self, data) -> str:
        #files = json.loads(data)["files"]
        files = data.get("files") if isinstance(data, dict) else None
        if not files:
            return ""
        
        max_resolution = 0
        best_url = ""

        for key, url in files.items():
            if key.startswith("mp4_"):
                # Извлекаем число из ключа (часть после "mp4_")
                try:
                    resolution = int(key.split("_", 1)[1])
                except Exception:
                    continue
                # Обновляем максимальное разрешение и ссылку
                if resolution > max_resolution:
                    max_resolution = resolution
                    best_url = url
        return best_url

    def get_video_from_vk(self, owner_id: str, video_id: str, access_key: Optional[str] = None) -> Optional[str]:
        try:
            data = self._vk.video.get(
                videos=f"{owner_id}_{video_id}{'' if not access_key else f'_{access_key}'}", 
                v=self._vk_api_version
                )
            err = data.get("error")
            if err:
                raise exceptions.VkApiError(err.get("error_code"), err.get("error_msg"))
            
            items = data.get("items") or data.get("response", {}).get("items") or []
            if not items:
                return None
            return self._get_highest_quality_video(items[0])
        except vk_api.VkApiError as e:
            raise
        except Exception as e:
            raise exceptions.VkConnectionError(str(e))
            #data = response.json()

            #if "response" in data:
            #    return self._get_highest_quality_video(data["response"]["items"][0])
            #elif "error" in data:
            #    error = data["error"]
            #    raise exceptions.VkApiError(error["error_code"], error["error_msg"])
            #else:
            #    raise exceptions.VkResponseError("Unexpected response format")
        #except requests.exceptions.RequestException as e:
        #    raise exceptions.VkConnectionError(f"Failed to connect to VK API: {e}")
        #except json.JSONDecodeError as e:
        #    raise exceptions.VkResponseError(f"Invalid JSON response: {e}")
    
    def get_group_name(self, group_id: str) -> str:
        try:
            data = self._vk.groups.getById(group_id=group_id, v=self._vk_api_version)
            #data = response.json()
            err = data.get("error")
            if err:
                raise exceptions.VkApiError(err.get("error_code"), err.get("error_msg"))
            
            if data.get("response"):
                return data["response"]["groups"][0]["name"]
            #elif "error" in data:
            #    error = data["error"]
            #    if self.log:
            #        self.log.error(f"VK API error for group {group_id}: {error}")
            #    raise exceptions.VkApiError(error["error_code"], error["error_msg"])
            else:
                if self.log:
                    self.log.error(f"Unexpected VK response format for group {group_id}")
                raise exceptions.VkResponseError("Unexpected response format")
            
        except vk_api.VkApiError as e:
            raise
        except Exception as e:
            raise exceptions.VkConnectionError(str(e))
        #except requests.exceptions.RequestException as e:
        #    if self.log:
        #        self.log.error(f"Network error for group {group_id}: {e}")
        #    raise exceptions.VkConnectionError(f"Failed to connect to VK API: {e}")
        #except json.JSONDecodeError as e:
        #    if self.log:
        #        self.log.error(f"JSON parse error for group {group_id}: {e}")
        #    raise exceptions.VkResponseError(f"Invalid JSON response: {e}")