"""
Обработчики для диспетчера.
Команды: /start, /help, создание заявки.
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes


async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /start — приветствие и главное меню."""
    user = update.effective_user
    keyboard = [
        [InlineKeyboardButton("➕ Новая заявка", callback_data="new_task")],
        [InlineKeyboardButton("📋 Мои заявки", callback_data="my_tasks")],
        [InlineKeyboardButton("👥 Исполнители", callback_data="workers")],
        [InlineKeyboardButton("❓ Помощь", callback_data="help")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"👋 Привет, {user.first_name}!\n\n"
        f"Я — диспетчерская для клининга.\n"
        f"Создаю заявки, назначаю исполнителей, веду учёт.\n\n"
        f"Выбери действие:",
        reply_markup=reply_markup,
    )


async def help_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /help — справка."""
    text = (
        "📖 **Справка**\n\n"
        "➕ **Новая заявка** — создать заявку на уборку\n"
        "📋 **Мои заявки** — посмотреть активные заявки\n"
        "👥 **Исполнители** — список ваших сотрудников\n\n"
        "Если что-то не работает — напишите организатору."
    )
    await update.message.reply_text(text)
