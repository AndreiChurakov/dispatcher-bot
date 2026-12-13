"""
Обработчики для диспетчера.
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, CallbackQueryHandler, MessageHandler, filters

from core.models import (
    get_first_company, create_task, get_workers, add_worker, get_worker,
    get_worker_tasks_count, assign_task, add_client, get_clients, create_company
)

# Состояния
(
    CLIENT_NAME, CLIENT_PHONE, ADDRESS, SERVICE_TYPE, SCHEDULED_AT, WORKERS_COUNT, COMMENT, CHOOSE_WORKER
) = range(8)

ADD_WORKER_NAME, ADD_WORKER_PHONE = range(100, 102)

async def setup_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка кнопки создания компании."""
    query = update.callback_query
    await query.answer()
    
    user = update.effective_user
    if get_first_company():
        await query.message.reply_text("ℹ️ Компания уже создана. Нажми /start.")
        return ConversationHandler.END
        
    create_company(name="Моя тестовая компания", tariff="basic", dispatcher_tg_id=str(user.id))
    await query.message.reply_text("✅ Компания создана! Нажми /start, чтобы увидеть меню.")
    return ConversationHandler.END

async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    keyboard = [
        [InlineKeyboardButton("➕ Новая заявка", callback_data="new_task")],
        [InlineKeyboardButton("📋 Мои заявки", callback_data="my_tasks")],
        [InlineKeyboardButton("👥 Исполнители", callback_data="workers_menu")],
        [InlineKeyboardButton("❓ Помощь", callback_data="help")],
    ]
    await update.message.reply_text(f"👋 Привет, {user.first_name}!\nВыбери действие:", reply_markup=InlineKeyboardMarkup(keyboard))

async def help_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("📖 **Справка**\n\n➕ Новая заявка\n👥 Исполнители")

async def menu_callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "new_task":
        await query.message.reply_text("➕ **Создание заявки**\n\nВведите имя клиента:")
        return CLIENT_NAME
    elif query.data == "my_tasks":
        await query.message.reply_text("📋 Список заявок (в разработке)")
        return ConversationHandler.END
    elif query.data == "workers_menu":
        keyboard = [
            [InlineKeyboardButton("➕ Добавить сотрудника", callback_data="add_worker")],
            [InlineKeyboardButton("📋 Список сотрудников", callback_data="list_workers")],
            [InlineKeyboardButton("⬅️ Назад в меню", callback_data="main_menu")],
        ]
        await query.message.reply_text("👥 **Управление исполнителями:**", reply_markup=InlineKeyboardMarkup(keyboard))
        return ConversationHandler.END
    elif query.data == "main_menu":
        await start_handler(update, context)
        return ConversationHandler.END
    elif query.data == "help":
        await help_handler(update, context)
        return ConversationHandler.END
    return ConversationHandler.END

async def get_client_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["client_name"] = update.message.text
    await update.message.reply_text("📱 Введите номер телефона клиента (например, +79991234567):")
    return CLIENT_PHONE

async def get_client_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["client_phone"] = update.message.text
    await update.message.reply_text("📍 Введите адрес:")
    return ADDRESS

async def get_address(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["address"] = update.message.text
    keyboard = [
        [InlineKeyboardButton("Поддерживающая", callback_data="service_regular")],
        [InlineKeyboardButton("Генеральная", callback_data="service_general")],
        [InlineKeyboardButton("После ремонта", callback_data="service_repair")],
    ]
    await update.message.reply_text("🧹 Выберите тип уборки:", reply_markup=InlineKeyboardMarkup(keyboard))
    return SERVICE_TYPE

async def get_service_type(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    service_map = {"service_regular": "Поддерживающая", "service_general": "Генеральная", "service_repair": "После ремонта"}
    context.user_data["service_type"] = service_map[query.data]
    await query.message.reply_text("🕐 Введите дату и время (например, 15.12.2026 14:00):")
    return SCHEDULED_AT

async def get_scheduled_at(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["scheduled_at"] = update.message.text
    keyboard = [[InlineKeyboardButton("1", callback_data="workers_1")], [InlineKeyboardButton("2", callback_data="workers_2")], [InlineKeyboardButton("3+", callback_data="workers_3")]]
    await update.message.reply_text("👷 Сколько исполнителей назначить?", reply_markup=InlineKeyboardMarkup(keyboard))
    return WORKERS_COUNT

async def get_workers_count(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["workers_count"] = query.data.replace("workers_", "")
    await query.message.reply_text("💬 Комментарий (необязательно). Напишите текст или нажмите кнопку:", 
                                   reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⏭ Пропустить", callback_data="skip_comment")]]))
    return COMMENT

async def get_comment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["comment"] = update.message.text
    return await _save_task_and_show_workers(update, context)

async def skip_comment_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["comment"] = None
    return await _save_task_and_show_workers(update, context)

async def _save_task_and_show_workers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    company = get_first_company()
    client_id = add_client(company["id"], context.user_data["client_name"], context.user_data["client_phone"], context.user_data["address"])
    
    task_id = create_task(
        company_id=company["id"],
        client_id=client_id,
        client_name=context.user_data["client_name"],
        client_phone=context.user_data["client_phone"],
        address=context.user_data["address"],
        service_type=context.user_data["service_type"],
        scheduled_at=context.user_data["scheduled_at"],
        comment=context.user_data.get("comment"),
        created_by=1
    )
    context.user_data["new_task_id"] = task_id
    return await show_workers_for_assignment(update, context)

async def show_workers_for_assignment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    company = get_first_company()
    workers = get_workers(company["id"])
    online_workers = [w for w in workers if w.get("status") == "online"] or workers

    if not online_workers:
        text = f"✅ Заявка #{context.user_data['new_task_id']} создана.\n\n⚠️ В системе нет исполнителей. Сначала добавьте их через меню «👥 Исполнители»."
        if query:
            await query.message.reply_text(text)
        else:
            await update.message.reply_text(text)
        return ConversationHandler.END

    keyboard = []
    for w in online_workers:
        cnt = get_worker_tasks_count(w["id"])
        status_icon = "🟢" if w.get("status") == "online" else "⚪️"
        keyboard.append([InlineKeyboardButton(f"{status_icon} {w['name']} (задач: {cnt})", callback_data=f"assign_{w['id']}")])
    keyboard.append([InlineKeyboardButton("⏭ Пропустить назначение", callback_data="skip_assignment")])
    
    text = f"✅ Заявка #{context.user_data['new_task_id']} создана.\n\nКому назначить задачу?"
    if query:
        await query.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    return CHOOSE_WORKER

async def assign_worker_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    worker_id = int(query.data.split("_")[1])
    task_id = context.user_data.get("new_task_id")
    
    if task_id:
        assign_task(task_id, worker_id)
        worker = get_worker(worker_id)
        await query.edit_message_text(f"✅ Задача #{task_id} назначена: **{worker['name']}**.")
    context.user_data.clear()
    return ConversationHandler.END

async def skip_assignment_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(f"✅ Заявка #{context.user_data.get('new_task_id')} создана, никому не назначена.")
    context.user_data.clear()
    return ConversationHandler.END

async def add_worker_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.message.reply_text("👤 Введите имя нового сотрудника:")
    return ADD_WORKER_NAME

async def add_worker_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["worker_name"] = update.message.text
    await update.message.reply_text("📱 Введите телефон сотрудника (или напишите «нет»):")
    return ADD_WORKER_PHONE

async def add_worker_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    phone = update.message.text if update.message.text.lower() != "нет" else None
    name = context.user_data["worker_name"]
    company = get_first_company()
    worker_id = add_worker(company["id"], name, phone)
    
    invite_link = f"https://t.me/YourBotUsername?start=worker_{worker_id}"
    await update.message.reply_text(f"✅ Сотрудник **{name}** добавлен.\nСсылка для него:\n`{invite_link}`", parse_mode="Markdown")
    context.user_data.clear()
    return ConversationHandler.END

async def cancel_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("❌ Отменено.")
    return ConversationHandler.END
