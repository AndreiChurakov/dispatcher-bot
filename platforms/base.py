"""
Абстрактный адаптер платформы.
Описывает интерфейс, который должны реализовать Telegram и VK.
Ядро работает только с этим интерфейсом — не знает, какой мессенджер.
"""

from abc import ABC, abstractmethod
from typing import Callable, Awaitable, Any


class BasePlatform(ABC):
    """Базовый класс для адаптеров мессенджеров."""

    @abstractmethod
    async def send_message(self, user_id: str, text: str, buttons: list = None):
        """Отправить сообщение пользователю.
        
        Args:
            user_id: ID пользователя в мессенджере
            text: Текст сообщения
            buttons: Список кнопок (формат зависит от платформы)
        """
        pass

    @abstractmethod
    async def send_photo(self, user_id: str, file_id: str, caption: str = None):
        """Отправить фото пользователю.
        
        Args:
            user_id: ID пользователя
            file_id: ID файла в мессенджере
            caption: Подпись к фото
        """
        pass

    @abstractmethod
    def register_handler(self, command: str, handler: Callable[..., Awaitable[Any]]):
        """Зарегистрировать обработчик команды.
        
        Args:
            command: Название команды (например, 'start')
            handler: Асинхронная функция-обработчик
        """
        pass

    @abstractmethod
    async def start(self):
        """Запустить бота (начать polling или webhook)."""
        pass

    @abstractmethod
    async def stop(self):
        """Остановить бота."""
        pass
