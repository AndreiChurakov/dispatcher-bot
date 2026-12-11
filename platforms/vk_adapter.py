"""
Адаптер ВКонтакте (заглушка).
Подключим, когда Telegram-версия заработает.
"""

from platforms.base import BasePlatform


class VKAdapter(BasePlatform):
    """VK-розетка для нашего ядра."""

    def __init__(self, token: str, group_id: str):
        self.token = token
        self.group_id = group_id
        print("⚠️ VK-адаптер пока в режиме заглушки")

    async def send_message(self, user_id: str, text: str, buttons: list = None):
        print(f"[VK Stub] Сообщение для {user_id}: {text}")

    async def send_photo(self, user_id: str, file_id: str, caption: str = None):
        print(f"[VK Stub] Фото для {user_id}: {file_id}")

    def register_handler(self, command: str, handler):
        print(f"[VK Stub] Обработчик {command} зарегистрирован")

    async def start(self):
        print("🚀 VK-адаптер (заглушка) запущен")

    async def stop(self):
        print("🛑 VK-адаптер остановлен")
