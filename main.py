"""
Точка входа. Запускает диспетчерскую.
"""

import os
from dotenv import load_dotenv
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ConversationHandler,
    filters,
)

from core.database import setup_database
from handlers.dispatcher import (
    start_handler,
    help_handler,
    menu_callback_handler,
    get_client_name,
    get_address,
    get_service_type,
    get_scheduled_at,
    get_workers_count,
    get_comment,
    cancel_handler,
    CLIENT_NAME,
    ADDRESS,
    SERVICE_TYPE,
    SCHEDULED_AT,
    WORKERS_COUNT,
    COMMENT,
)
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

    # 4. ConversationHandler для создания заявки (диспетчер)
    conv_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(menu_callback_handler, pattern="^new_task$")],
        states={
            CLIENT_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_client_name)],
            ADDRESS: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_address)],
            SERVICE_TYPE: [CallbackQueryHandler(get_service_type, pattern="^service_")],
            SCHEDULED_AT: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_scheduled_at)],
            WORKERS_COUNT: [CallbackQueryHandler(get_workers_count, pattern="^workers_")],
            COMMENT: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_comment)],
        },
        fallbacks=[CommandHandler("cancel", cancel_handler)],
    )
    app.add_handler(conv_handler)

    # 5. Обработчики диспетчера
    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(CommandHandler("help", help_handler))

    # 6. Обработчики исполнителя
    app.add_handler(CommandHandler("start", worker_start_handler))
    app.add_handler(CommandHandler("tasks", worker_tasks_handler))
    app.add_handler(CallbackQueryHandler(worker_status_handler, pattern="^(accept_|in_progress_|done_)"))
    app.add_handler(MessageHandler(filters.PHOTO, worker_photo_handler))

    # 7. Запустить
    print("🤖 Бот запущен. Жду команды...")
    app.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()
