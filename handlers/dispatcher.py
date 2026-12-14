"""
Обработчики для диспетчера.
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, CallbackQueryHandler, MessageHandler, filters

from core.models import (
    get_first_company, create_task, get_workers, add_worker, get_worker,
    get_worker_tasks_count, assign_task, add_client, get_clients, get_company,
    get_workers_count, update_worker_status, get_worker_active_tasks
)

# Состояния для создания заявки
(
    CLIENT_NAME, CLIENT_PHONE, ADDRESS, SERVICE_TYPE, SCHEDULED_AT, WORKERS_COUNT, COMMENT, CHOOSE_WORKER
) = range(8)

# Состояния для добавления исполнителя
ADD_WORKER_NAME, ADD_WORKER_PHONE = range(100, 102)

# ─── Главное меню ───────────────────────────────────────────

async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    keyboard = [
        [InlineKeyboardButton("➕ Новая заявка", callback_data="new_task")],
        [InlineKeyboardButton("👥 Исполнители", callback_data="workers_menu")],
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
    elif query.data == "workers_menu":
        await workers_menu(update, context)
        return ConversationHandler.END
    elif query.data == "main_menu":
        await start_handler(update, context)
        return ConversationHandler.END
    return ConversationHandler.END

# ─── Создание заявки ────────────────────────────────────────

async def get_client_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["client_name"] = update.message.text
    await update.message.reply_text("📱 Введите номер телефона клиента:")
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
    await query.message.reply_text("💬 Комментарий (необязательно).", 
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
        text = f"✅ Заявка #{context.user_data['new_task_id']} создана.\n\n⚠️ В системе нет исполнителей. Добавьте их через меню «👥 Исполнители»."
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

# ─── Управление исполнителями ───────────────────────────────

async def workers_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    company = get_first_company()
    count = get_workers_count(company["id"])
    max_allowed = company["max_workers"]
    
    keyboard = [
        [InlineKeyboardButton("➕ Добавить сотрудника", callback_data="add_worker")],
        [InlineKeyboardButton(f"📋 Список ({count}/{max_allowed})", callback_data="list_workers")],
        [InlineKeyboardButton("🗑 Удалить сотрудника", callback_data="delete_worker_menu")],
        [InlineKeyboardButton("⬅️ Назад в меню", callback_data="main_menu")],
    ]
    await query.message.reply_text(f"👥 **Управление исполнителями**\nТариф: {company['tariff'].upper()}\nМест: {count} из {max_allowed}", reply_markup=InlineKeyboardMarkup(keyboard))

async def add_worker_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    company = get_first_company()
    current_count = get_workers_count(company["id"])
    max_allowed = company["max_workers"]
    
    if current_count >= max_allowed:
        await query.message.reply_text(
            f"⚠️ **Достигнут лимит тарифа!**\n\n"
            f"У вас тариф **{company['tariff'].upper()}** (максимум {max_allowed} сотрудников).\n"
            f"Сейчас в системе: {current_count}.\n\n"
            f"Чтобы добавить больше, перейдите на тариф Про (10 чел.) или Бизнес (25 чел.)."
        )
        return ConversationHandler.END
    
    await query.message.reply_text(f"👤 Введите имя нового сотрудника (всего: {current_count}/{max_allowed}):")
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

async def list_workers_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    company = get_first_company()
    workers = get_workers(company["id"])
    
    if not workers:
        await query.message.reply_text("📋 Список сотрудников пуст.")
        return
        
    text = "📋 **Список сотрудников:**\n\n"
    for w in workers:
        status = "🟢 Онлайн" if w.get("status") == "online" else "⚪️ Офлайн"
        cnt = get_worker_tasks_count(w["id"])
        text += f"• {w['name']} — {status} (задач: {cnt})\n"
        
    await query.message.reply_text(text)

async def delete_worker_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    company = get_first_company()
    workers = get_workers(company["id"])
    
    if not workers:
        await query.message.reply_text("📋 Список сотрудников пуст.")
        return
        
    keyboard = []
    for w in workers:
        keyboard.append([InlineKeyboardButton(f"❌ {w['name']}", callback_data=f"delete_worker_{w['id']}")])
    keyboard.append([InlineKeyboardButton("⬅️ Назад", callback_data="workers_menu")])
    
    await query.message.reply_text("Кого удалить? (он не будет удален из базы, но перестанет занимать место в тарифе):", reply_markup=InlineKeyboardMarkup(keyboard))

async def delete_worker_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    worker_id = int(query.data.split("_")[2])
    worker = get_worker(worker_id)
    
    from core.models import get_conn
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE workers SET is_active = 0 WHERE id = %s", (worker_id,))
    conn.commit()
    cur.close()
    conn.close()
    
    await query.edit_message_text(f"🗑 Сотрудник **{worker['name']}** деактивирован. Место в тарифе освобождено.")

async def cancel_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("❌ Отменено.")
    return ConversationHandler.END
