class SettingsController:
    def set_vk_token(self, token_value: str) -> bool:
        token = Token(token_value, platform='vk')
        
        try:
            self._vk_client = VkClient.create_validated(token)
            self._config_repo.save_vk_token(token)
            return True
        except InvalidTokenError as e:
            self._notification_service.notify_user(
                f"Невалидный VK токен: {str(e)}", 
                level="ERROR"
            )
            return False
    
    def get_vk_client(self) -> Optional[VkClient]:
        """Возвращает клиент только если он валиден"""
        if hasattr(self, '_vk_client'):
            # Дополнительная проверка, что токен не истёк
            try:
                self._vk_client._vk.users.get()
                return self._vk_client
            except VkApiError:
                self._notification_service.notify_user(
                    "VK токен истёк, требуется обновление",
                    level="WARNING"
                )
        return None