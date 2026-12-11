"""
Точка входа. Запускает диспетчерскую.
"""

import os
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from core.database import setup_database
from handlers.dispatcher import start_handler


def main():
    """Запустить бота."""
    # 1. Загрузить переменные окружения
    load_dotenv()
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise ValueError("TELEGRAM_BOT_TOKEN не найден в .env")

    # 2. Инициализировать базу данных
    setup_database()

    # 3. Создать приложение
    app = Application.builder().token(token).build()

    # 4. Зарегистрировать обработчики
    app.add_handler(CommandHandler("start", start_handler))

    # 5. Запустить
    print("🤖 Бот запущен")
    app.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()
