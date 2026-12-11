"""
Обработчики для исполнителя.
Команды: /start, /tasks, смена статусов, отправка фото.
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from core.models import (
    get_worker_by_tg,
    get_worker_active_tasks,
    update_assignment_status,
    add_photo,
)


async def worker_start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /start для исполнителя."""
    user = update.effective_user
    worker = get_worker_by_tg(str(user.id))
    
    if not worker:
        await update.message.reply_text(
            "👋 Привет! Ты ещё не добавлен в систему.\n\n"
            "Попроси диспетчера добавить тебя в список исполнителей."
        )
        return
    
    keyboard = [
        [InlineKeyboardButton("📋 Мои задачи", callback_data="my_tasks")],
        [InlineKeyboardButton("❓ Помощь", callback_data="help")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"👋 Привет, {worker['name']}!\n\n"
        f"Ты подключён к системе.\n"
        f"Здесь ты получаешь задачи, меняешь статусы и отправляешь фотоотчёты.\n\n"
        f"Выбери действие:",
        reply_markup=reply_markup,
    )


async def worker_tasks_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать активные задачи исполнителя."""
    user = update.effective_user
    worker = get_worker_by_tg(str(user.id))
    
    if not worker:
        await update.message.reply_text("Ты не добавлен в систему.")
        return
    
    tasks = get_worker_active_tasks(worker['id'])
    
    if not tasks:
        await update.message.reply_text("✅ У тебя сейчас нет активных задач.")
        return
    
    for task in tasks:
        text = (
            f"📋 **Задача #{task['id']}**\n\n"
            f"👤 Клиент: {task['client_name']}\n"
            f"📍 Адрес: {task['address']}\n"
            f"🧹 Услуга: {task['service_type']}\n"
            f"🕐 Когда: {task['scheduled_at']}\n"
            f"📊 Статус: {task['assignment_status']}\n"
        )
        
        keyboard = [
            [InlineKeyboardButton("✅ Принял", callback_data=f"accept_{task['assignment_id']}")],
            [InlineKeyboardButton("📍 На объекте", callback_data=f"in_progress_{task['assignment_id']}")],
            [InlineKeyboardButton("🏁 Закончил", callback_data=f"done_{task['assignment_id']}")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(text, reply_markup=reply_markup)


async def worker_status_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка нажатия кнопок статуса."""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    if data.startswith("accept_"):
        assignment_id = int(data.split("_")[1])
        update_assignment_status(assignment_id, "accepted")
        await query.edit_message_text("✅ Статус изменён: Принял")
    
    elif data.startswith("in_progress_"):
        assignment_id = int(data.split("_")[1])
        update_assignment_status(assignment_id, "in_progress")
        await query.edit_message_text("📍 Статус изменён: На объекте")
    
    elif data.startswith("done_"):
        assignment_id = int(data.split("_")[1])
        update_assignment_status(assignment_id, "done")
        await query.edit_message_text("🏁 Статус изменён: Закончил\n\nТеперь отправь фотоотчёт (1–3 фото).")


async def worker_photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка фото от исполнителя."""
    user = update.effective_user
    worker = get_worker_by_tg(str(user.id))
    
    if not worker:
        return
    
    if update.message.photo:
        photo = update.message.photo[-1]
        file_id = photo.file_id
        
        # Найти последнюю задачу исполнителя
        tasks = get_worker_active_tasks(worker['id'])
        if tasks:
            last_task = tasks[0]
            add_photo(last_task['id'], worker['id'], file_id)
            await update.message.reply_text("📸 Фото сохранено. Отправь ещё или напиши /tasks.")
        else:
            await update.message.reply_text("У тебя нет активных задач.")
