import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ConversationHandler, ContextTypes, filters

from core.database import setup_database
from core.models import get_first_company, create_company, is_dispatcher
from handlers.dispatcher import (
    start_handler, help_handler, menu_callback_handler, get_client_name, get_client_phone,
    get_address, get_service_type, get_scheduled_at, get_workers_count, get_comment, skip_comment_handler,
    assign_worker_handler, skip_assignment_handler, add_worker_start, add_worker_name, add_worker_phone,
    cancel_handler, workers_menu, list_workers_handler, delete_worker_menu, delete_worker_confirm,
    CLIENT_NAME, CLIENT_PHONE, ADDRESS, SERVICE_TYPE, SCHEDULED_AT, WORKERS_COUNT, COMMENT, CHOOSE_WORKER, ADD_WORKER_NAME, ADD_WORKER_PHONE
)
from handlers.worker import worker_start_handler, worker_tasks_handler, worker_status_handler, worker_photo_handler

# --- Заглушка для Render (GET + HEAD) ---
def run_dummy_server():
    port = int(os.environ.get("PORT", 10000))
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")
        def do_HEAD(self):
            self.send_response(200)
            self.end_headers()
        def log_message(self, format, *args):
            pass
    server = HTTPServer(("0.0.0.0", port), Handler)
    server.serve_forever()
# ----------------------------------------

def main():
    load_dotenv()
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token: raise ValueError("Нет токена TELEGRAM_BOT_TOKEN")
    
    if not os.getenv("DATABASE_URL"):
        raise ValueError("Нет переменной DATABASE_URL")

    threading.Thread(target=run_dummy_server, daemon=True).start()
    setup_database()
    app = Application.builder().token(token).build()

    # --- ДИАГНОСТИКА: ловит ВСЕ нажатия кнопок и пишет в лог ---
    async def debug_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        print(f"DEBUG получен callback: {query.data}")
        await query.answer()
    app.add_handler(CallbackQueryHandler(debug_callback))
    # ------------------------------------------------------------

    async def setup_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        user = update.effective_user
        if get_first_company():
            await query.message.reply_text("ℹ️ Компания уже создана. Нажми /start.")
            return ConversationHandler.END
        create_company(name="Моя тестовая компания", tariff="basic", dispatcher_tg_id=str(user.id))
        await query.message.reply_text("✅ Компания создана! Нажми /start, чтобы увидеть меню.")
        return ConversationHandler.END

    async def start_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        company = get_first_company()
        
        if not company:
            await update.message.reply_text(
                "👋 Привет! Я — диспетчерская.\n\n"
                "Похоже, ты здесь впервые. Нажми кнопку ниже, чтобы создать свою компанию и стать диспетчером.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🚀 Настроить компанию", callback_data="setup_company")]])
            )
            return

        if is_dispatcher(company["id"], str(user.id)):
            await start_handler(update, context)
        else:
            await worker_start_handler(update, context)

    conv_handler = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(menu_callback_handler, pattern="^(new_task|workers_menu|main_menu|help)$"),
            CallbackQueryHandler(add_worker_start, pattern="^add_worker$"),
            CallbackQueryHandler(setup_callback, pattern="^setup_company$"),
            CallbackQueryHandler(list_workers_handler, pattern="^list_workers$"),
            CallbackQueryHandler(delete_worker_menu, pattern="^delete_worker_menu$"),
            CallbackQueryHandler(delete_worker_confirm, pattern="^delete_worker_"),
        ],
        states={
            CLIENT_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_client_name)],
            CLIENT_PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_client_phone)],
            ADDRESS: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_address)],
            SERVICE_TYPE: [CallbackQueryHandler(get_service_type, pattern="^service_")],
            SCHEDULED_AT: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_scheduled_at)],
            WORKERS_COUNT: [CallbackQueryHandler(get_workers_count, pattern="^workers_")],
            COMMENT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_comment),
                CallbackQueryHandler(skip_comment_handler, pattern="^skip_comment$")
            ],
            CHOOSE_WORKER: [
                CallbackQueryHandler(assign_worker_handler, pattern="^assign_"),
                CallbackQueryHandler(skip_assignment_handler, pattern="^skip_assignment$"),
            ],
            ADD_WORKER_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_worker_name)],
            ADD_WORKER_PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_worker_phone)],
        },
        fallbacks=[CommandHandler("cancel", cancel_handler)],
        per_message=False
    )
    app.add_handler(conv_handler)

    app.add_handler(CommandHandler("start", start_router))
    app.add_handler(CommandHandler("help", help_handler))
    app.add_handler(CommandHandler("tasks", worker_tasks_handler))
    
    app.add_handler(CallbackQueryHandler(worker_status_handler, pattern="^(accept_|in_progress_|done_)"))
    app.add_handler(MessageHandler(filters.PHOTO, worker_photo_handler))

    print("🤖 Бот запущен на Render (PostgreSQL) с заглушкой порта...")
    app.run_polling(allowed_updates=["message", "callback_query"])

if __name__ == "__main__":
    main()
