"""
Точка входа. Запускает диспетчерскую.
"""

import os
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)

from core.database import setup_database
from core.models import get_first_company, create_company, is_dispatcher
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


async def setup_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Одноразовая команда /setup — создаёт тестовую компанию и делает тебя диспетчером."""
    user = update.effective_user
    company = get_first_company()

    if company:
        await update.message.reply_text(
            f"ℹ️ Компания уже настроена: «{company['name']}»\n"
            f"Диспетчер: {company['dispatcher_tg_id']}\n"
            f"Тариф: {company['tariff']}"
        )
        return

    company_id = create_company(
        name="Моя тестовая компания",
        tariff="basic",
        dispatcher_tg_id=str(user.id),
    )
    await update.message.reply_text(
        f"✅ Компания создана (id={company_id}).\n"
        f"Ты — диспетчер: {user.id}\n\n"
        f"Теперь нажми /start — увидишь меню диспетчера."
    )


def main():
    """Запустить бота."""
    load_dotenv()
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise ValueError("TELEGRAM_BOT_TOKEN не найден (проверь Secrets в GitHub Actions)")

    setup_database()

    app = Application.builder().token(token).build()

    # ConversationHandler для создания заявки (диспетчер)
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

    # Команды
    app.add_handler(CommandHandler("setup", setup_handler))
    app.add_handler(CommandHandler("help", help_handler))
    app.add_handler(CommandHandler("tasks", worker_tasks_handler))

    # Единый /start — сам решает, кто перед ним (диспетчер или исполнитель)
    async def start_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        company = get_first_company()
        if company and is_dispatcher(company["id"], str(user.id)):
            await start_handler(update, context)
        else:
            await worker_start_handler(update, context)

    app.add_handler(CommandHandler("start", start_router))

    # Статусы и фото (исполнитель)
    app.add_handler(CallbackQueryHandler(worker_status_handler, pattern="^(accept_|in_progress_|done_)"))
    app.add_handler(MessageHandler(filters.PHOTO, worker_photo_handler))

    print("🤖 Бот запущен. Жду команды...")
    app.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()
