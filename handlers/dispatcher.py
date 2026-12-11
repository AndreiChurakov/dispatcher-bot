"""
Обработчики для диспетчера.
Команды: /start, /help, создание заявки, просмотр заявок, управление исполнителями.
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, CallbackQueryHandler, MessageHandler, filters

from core.models import (
    create_task,
    get_company_tasks,
    get_workers,
    add_worker,
    get_company,
)

# Состояния для создания заявки
(
    CLIENT_NAME,
    ADDRESS,
    SERVICE_TYPE,
    SCHEDULED_AT,
    WORKERS_COUNT,
    COMMENT,
) = range(6)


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


async def menu_callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик нажатий на кнопки главного меню."""
    query = update.callback_query
    await query.answer()
    
    if query.data == "new_task":
        await query.message.reply_text(
            "➕ **Создание заявки**\n\n"
            "Введите имя клиента:",
            parse_mode="HTML",
        )
        return CLIENT_NAME
    
    elif query.data == "my_tasks":
        # Пока заглушка — потом добавим реальную выборку
        await query.message.reply_text("📋 Список заявок (в разработке)")
        return ConversationHandler.END
    
    elif query.data == "workers":
        # Пока заглушка
        await query.message.reply_text("👥 Список исполнителей (в разработке)")
        return ConversationHandler.END
    
    elif query.data == "help":
        await help_handler(update, context)
        return ConversationHandler.END
    
    return ConversationHandler.END


async def get_client_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Шаг 1: имя клиента."""
    context.user_data["client_name"] = update.message.text
    await update.message.reply_text("📍 Введите адрес:")
    return ADDRESS


async def get_address(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Шаг 2: адрес."""
    context.user_data["address"] = update.message.text
    keyboard = [
        [InlineKeyboardButton("Поддерживающая", callback_data="service_regular")],
        [InlineKeyboardButton("Генеральная", callback_data="service_general")],
        [InlineKeyboardButton("После ремонта", callback_data="service_repair")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("🧹 Выберите тип уборки:", reply_markup=reply_markup)
    return SERVICE_TYPE


async def get_service_type(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Шаг 3: тип уборки."""
    query = update.callback_query
    await query.answer()
    service_map = {
        "service_regular": "Поддерживающая",
        "service_general": "Генеральная",
        "service_repair": "После ремонта",
    }
    context.user_data["service_type"] = service_map[query.data]
    await query.message.reply_text("🕐 Введите дату и время (например, 15.12.2026 14:00):")
    return SCHEDULED_AT


async def get_scheduled_at(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Шаг 4: дата и время."""
    context.user_data["scheduled_at"] = update.message.text
    keyboard = [
        [InlineKeyboardButton("1", callback_data="workers_1")],
        [InlineKeyboardButton("2", callback_data="workers_2")],
        [InlineKeyboardButton("3", callback_data="workers_3")],
        [InlineKeyboardButton("4+", callback_data="workers_4")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("👷 Сколько исполнителей назначить?", reply_markup=reply_markup)
    return WORKERS_COUNT


async def get_workers_count(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Шаг 5: количество исполнителей."""
    query = update.callback_query
    await query.answer()
    context.user_data["workers_count"] = query.data.replace("workers_", "")
    await query.message.reply_text("💬 Комментарий (необязательно, или отправьте /skip):")
    return COMMENT


async def get_comment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Шаг 6: комментарий (необязательно)."""
    comment = update.message.text if update.message.text != "/skip" else None
    context.user_data["comment"] = comment
    
    # Создаём заявку
    task_id = create_task(
        company_id=1,  # Пока заглушка — потом будем брать из настроек
        client_name=context.user_data["client_name"],
        address=context.user_data["address"],
        service_type=context.user_data["service_type"],
        scheduled_at=context.user_data["scheduled_at"],
        comment=context.user_data.get("comment"),
    )
    
    await update.message.reply_text(
        f"✅ Заявка #{task_id} создана!\n\n"
        f"👤 Клиент: {context.user_data['client_name']}\n"
        f"📍 Адрес: {context.user_data['address']}\n"
        f"🧹 Услуга: {context.user_data['service_type']}\n"
        f"🕐 Когда: {context.user_data['scheduled_at']}\n"
        f"👷 Исполнителей: {context.user_data['workers_count']}\n"
        f"💬 Комментарий: {comment or 'нет'}",
    )
    
    # Очищаем данные
    context.user_data.clear()
    return ConversationHandler.END


async def cancel_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена создания заявки."""
    context.user_data.clear()
    await update.message.reply_text("❌ Создание заявки отменено.")
    return ConversationHandler.END
