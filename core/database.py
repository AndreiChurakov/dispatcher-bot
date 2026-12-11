"""
Инициализация базы данных.
Вызывается один раз при старте бота.
"""

from core.models import init_db


def setup_database():
    """Создать таблицы, если их нет."""
    init_db()
    print("✅ База данных готова")
