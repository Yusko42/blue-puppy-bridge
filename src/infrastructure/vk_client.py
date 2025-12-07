from domain.vk_iface import IVkClient
from domain.entities.token import Token
from typing import Optional
import exceptions
import requests
import vk_api
import json

class VkClient(IVkClient):
    # Если бросается исключение, то не инстанцируется VkClient -> Надо вводить токен заново! Но это уже вопросы к SettingsController
    @staticmethod
    def validate_token(access_token: Token) -> bool:
        try:
            vk_session = vk_api.VkApi(token=access_token.get_token())
            vk = vk_session.get_api()
            vk.users.get()
            return True
        except vk_api.VkApiError as e:
            if 'invalid access_token' in str(e):
                return False
            raise

    @classmethod
    def create_validated(cls, access_token: Token) -> 'VkClient':
        if not cls.validate_token(access_token):
            raise Exception(f"Invalid VK token: {access_token.get_token()[:10]}...")
        return cls(access_token)

    # Token получен от SettigsController (после проверки валидности и т. д.)
    def __init__(self, access_token: Token):
        self._vk_session = vk_api.VkApi(token=access_token.get_token())
        self._vk = self._vk_session.get_api()
        self._vk_api_version = '5.199'  #Актуально на момент разработки     

    # Default: пользователь получает первые 10 постов
    def get_posts_from_vk(self, vk_domain: str, count: int) -> dict:
        try:
            response = self._vk.wall.get(
                domain=vk_domain, 
                count=count, 
                v=self._vk_api_version
                ) 
            data = response.json()
            
            if "response" in data:
                items = data["response"]["items"]
                return items
            elif "error" in data:
                error = data["error"]
                raise exceptions.VkApiError(error["error_code"], error["error_msg"])
            else:
                raise exceptions.VkResponseError("Unexpected response format")
        except requests.exceptions.RequestException as e:
            raise exceptions.VkConnectionError(f"Failed to connect to VK API: {e}")
        except json.JSONDecodeError as e:
            raise exceptions.VkResponseError(f"Invalid JSON response: {e}")
    
    def _get_highest_quality_video(self, data) -> str:
        files = json.loads(data)["files"]
        max_resolution = 0
        best_url = ""

        for key, url in files.items():
            if key.startswith("mp4_"):
                # Извлекаем число из ключа (часть после "mp4_")
                resolution = int(key.split("_")[1])
                # Обновляем максимальное разрешение и ссылку
                if resolution > max_resolution:
                    max_resolution = resolution
                    best_url = url
        return best_url

    def get_video_from_vk(self, owner_id: str, video_id: str, access_key: Optional[str] = None) -> str:
        try:
            response = self._vk.video.get(
                videos=f"-{owner_id}_{video_id}{'' if not access_key else f'_{access_key}'}", 
                v=self._vk_api_version
                )
            data = response.json()

            if "response" in data:
                return self._get_highest_quality_video(data["response"]["items"][0])
            elif "error" in data:
                error = data["error"]
                raise exceptions.VkApiError(error["error_code"], error["error_msg"])
            else:
                raise exceptions.VkResponseError("Unexpected response format")
        except requests.exceptions.RequestException as e:
            raise exceptions.VkConnectionError(f"Failed to connect to VK API: {e}")
        except json.JSONDecodeError as e:
            raise exceptions.VkResponseError(f"Invalid JSON response: {e}")
    
    def get_group_name(self, group_id: str) -> str:
        try:
            response = self._vk.groups.getById(group_id=group_id, v=self._vk_api_version)
            data = response.json()
            if "response" in data:
                return data["response"]["groups"][0]["name"]
            elif "error" in data:
                error = data["error"]
                #logger.error(f"VK API error for group {group_id}: {error}")
                raise exceptions.VkApiError(error["error_code"], error["error_msg"])
            else:
                #logger.error(f"Unexpected VK response format for group {group_id}")
                raise exceptions.VkResponseError("Unexpected response format")
        except requests.exceptions.RequestException as e:
            #logger.error(f"Network error for group {group_id}: {e}")
            raise exceptions.VkConnectionError(f"Failed to connect to VK API: {e}")
        except json.JSONDecodeError as e:
            #logger.error(f"JSON parse error for group {group_id}: {e}")
            raise exceptions.VkResponseError(f"Invalid JSON response: {e}")