"""
Точка входа. Запускает диспетчерскую.
"""

import os
from dotenv import load_dotenv
from telegram.ext import Application, CommandHandler, CallbackQueryHandler

from core.database import setup_database
from handlers.dispatcher import start_handler, help_handler
from handlers.worker import (
    worker_start_handler,
    worker_tasks_handler,
    worker_status_handler,
    worker_photo_handler,
)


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

    # 4. Обработчики диспетчера
    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(CommandHandler("help", help_handler))

    # 5. Обработчики исполнителя
    app.add_handler(CommandHandler("tasks", worker_tasks_handler))
    app.add_handler(CallbackQueryHandler(worker_status_handler, pattern="^(accept_|in_progress_|done_)"))

    # 6. Запустить
    print("🤖 Бот запущен. Жду команды...")
    app.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()
