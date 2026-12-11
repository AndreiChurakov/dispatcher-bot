"""
Адаптер Telegram.
Реализует интерфейс BasePlatform для python-telegram-bot.
"""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler

from platforms.base import BasePlatform


class TelegramAdapter(BasePlatform):
    """Telegram-розетка для нашего ядра."""

    def __init__(self, token: str):
        self.token = token
        self.app = Application.builder().token(token).build()

    async def send_message(self, user_id: str, text: str, buttons: list = None):
        """Отправить текстовое сообщение с кнопками.
        
        Args:
            user_id: Telegram ID пользователя
            text: Текст (поддерживает HTML-разметку)
            buttons: Список строк кнопок. Формат: [[["Текст", "callback_data"]], ...]
        """
        reply_markup = None
        if buttons:
            keyboard = [
                [InlineKeyboardButton(text=btn[0], callback_data=btn[1]) for btn in row]
                for row in buttons
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
        
        await self.app.bot.send_message(
            chat_id=user_id,
            text=text,
            reply_markup=reply_markup,
            parse_mode="HTML",
        )

    async def send_photo(self, user_id: str, file_id: str, caption: str = None):
        """Отправить фото."""
        await self.app.bot.send_photo(
            chat_id=user_id,
            photo=file_id,
            caption=caption,
            parse_mode="HTML",
        )

    def register_handler(self, command: str, handler):
        """Зарегистрировать обработчик команды или нажатия кнопки."""
        if command.startswith("/"):
            # Обычная команда, например /start
            self.app.add_handler(CommandHandler(command[1:], handler))
        else:
            # Нажатие на inline-кнопку (callback_data)
            self.app.add_handler(CallbackQueryHandler(handler, pattern=command))

    async def start(self):
        """Запустить бота (polling)."""
        print("🚀 Telegram-адаптер запущен")
        await self.app.run_polling(allowed_updates=["message", "callback_query"])

    async def stop(self):
        """Остановить бота."""
        await self.app.stop()
        await self.app.shutdown()
