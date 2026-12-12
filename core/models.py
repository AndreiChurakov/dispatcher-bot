"""
Модели базы данных.
SQLite, без ORM — чтобы не тянуть лишние зависимости.
Таблицы: companies, workers, tasks, task_assignments, photos.
"""

import sqlite3
from datetime import datetime
from typing import List, Optional, Tuple


DB_NAME = "dispatcher.db"


def get_conn() -> sqlite3.Connection:
    """Открыть соединение с базой."""
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """Создать таблицы, если их нет."""
    conn = get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS companies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            tariff TEXT NOT NULL DEFAULT 'basic' CHECK(tariff IN ('basic', 'pro')),
            max_workers INTEGER NOT NULL DEFAULT 10,
            max_tasks_per_month INTEGER NOT NULL DEFAULT 500,
            bot_token TEXT,
            dispatcher_tg_id TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS workers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            phone TEXT,
            tg_id TEXT,
            vk_id TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER NOT NULL,
            client_name TEXT NOT NULL,
            address TEXT NOT NULL,
            service_type TEXT NOT NULL,
            scheduled_at TEXT NOT NULL,
            comment TEXT,
            status TEXT NOT NULL DEFAULT 'new'
                CHECK(status IN ('new', 'assigned', 'accepted', 'in_progress', 'done', 'cancelled')),
            created_by INTEGER,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS task_assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            worker_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'assigned'
                CHECK(status IN ('assigned', 'accepted', 'in_progress', 'done')),
            assigned_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
            FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            worker_id INTEGER NOT NULL,
            file_id TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
            FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE
        );
    """)
    conn.commit()
    conn.close()


# ─── Компании ───────────────────────────────────────────────

def create_company(name: str, tariff: str = "basic",
                   dispatcher_tg_id: str = None,
                   bot_token: str = None) -> int:
    """Создать компанию. Возвращает id."""
    limits = {
        "basic": {"workers": 10, "tasks": 500},
        "pro":   {"workers": 30, "tasks": 3000},
    }
    lim = limits[tariff]
    conn = get_conn()
    cur = conn.execute(
        """INSERT INTO companies
           (name, tariff, max_workers, max_tasks_per_month, bot_token, dispatcher_tg_id)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (name, tariff, lim["workers"], lim["tasks"], bot_token, dispatcher_tg_id),
    )
    conn.commit()
    cid = cur.lastrowid
    conn.close()
    return cid


def get_company(company_id: int) -> Optional[dict]:
    conn = get_conn()
    row = conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_company_by_token(bot_token: str) -> Optional[dict]:
    """Найти компанию по токену её бота."""
    conn = get_conn()
    row = conn.execute("SELECT * FROM companies WHERE bot_token = ?", (bot_token,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_first_company() -> Optional[dict]:
    """Первая компания (для теста на себе)."""
    conn = get_conn()
    row = conn.execute("SELECT * FROM companies ORDER BY id LIMIT 1").fetchone()
    conn.close()
    return dict(row) if row else None


def update_company_tariff(company_id: int, tariff: str):
    """Сменить тариф. Пересчитывает лимиты."""
    limits = {
        "basic": {"workers": 10, "tasks": 500},
        "pro":   {"workers": 30, "tasks": 3000},
    }
    lim = limits[tariff]
    conn = get_conn()
    conn.execute(
        """UPDATE companies
           SET tariff = ?, max_workers = ?, max_tasks_per_month = ?
           WHERE id = ?""",
        (tariff, lim["workers"], lim["tasks"], company_id),
    )
    conn.commit()
    conn.close()


def update_company_dispatcher(company_id: int, dispatcher_tg_id: str):
    """Сменить диспетчера компании."""
    conn = get_conn()
    conn.execute(
        "UPDATE companies SET dispatcher_tg_id = ? WHERE id = ?",
        (dispatcher_tg_id, company_id),
    )
    conn.commit()
    conn.close()


def is_dispatcher(company_id: int, tg_id: str) -> bool:
    """Проверить, является ли пользователь диспетчером компании."""
    company = get_company(company_id)
    if not company:
        return False
    return str(company.get("dispatcher_tg_id")) == str(tg_id)


# ─── Исполнители ────────────────────────────────────────────

def add_worker(company_id: int, name: str, phone: str = None,
               tg_id: str = None, vk_id: str = None) -> int:
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO workers (company_id, name, phone, tg_id, vk_id) VALUES (?, ?, ?, ?, ?)",
        (company_id, name, phone, tg_id, vk_id),
    )
    conn.commit()
    wid = cur.lastrowid
    conn.close()
    return wid


def get_workers(company_id: int, active_only: bool = True) -> List[dict]:
    conn = get_conn()
    q = "SELECT * FROM workers WHERE company_id = ?"
    params: list = [company_id]
    if active_only:
        q += " AND is_active = 1"
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_worker_by_tg(tg_id: str) -> Optional[dict]:
    conn = get_conn()
    row = conn.execute("SELECT * FROM workers WHERE tg_id = ?", (tg_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_worker_by_vk(vk_id: str) -> Optional[dict]:
    conn = get_conn()
    row = conn.execute("SELECT * FROM workers WHERE vk_id = ?", (vk_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


# ─── Заявки ─────────────────────────────────────────────────

def create_task(company_id: int, client_name: str, address: str,
                service_type: str, scheduled_at: str,
                comment: str = None, created_by: int = None) -> int:
    conn = get_conn()
    cur = conn.execute(
        """INSERT INTO tasks
           (company_id, client_name, address, service_type, scheduled_at, comment, created_by)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (company_id, client_name, address, service_type, scheduled_at, comment, created_by),
    )
    conn.commit()
    tid = cur.lastrowid
    conn.close()
    return tid


def get_task(task_id: int) -> Optional[dict]:
    conn = get_conn()
    row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_company_tasks(company_id: int, status: str = None,
                      limit: int = 50) -> List[dict]:
    conn = get_conn()
    q = "SELECT * FROM tasks WHERE company_id = ?"
    params: list = [company_id]
    if status:
        q += " AND status = ?"
        params.append(status)
    q += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_task_status(task_id: int, status: str):
    conn = get_conn()
    conn.execute("UPDATE tasks SET status = ? WHERE id = ?", (status, task_id))
    conn.commit()
    conn.close()


# ─── Назначения ─────────────────────────────────────────────

def assign_task(task_id: int, worker_id: int):
    conn = get_conn()
    conn.execute(
        "INSERT INTO task_assignments (task_id, worker_id) VALUES (?, ?)",
        (task_id, worker_id),
    )
    conn.execute("UPDATE tasks SET status = 'assigned' WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()


def get_assignments(task_id: int) -> List[dict]:
    conn = get_conn()
    rows = conn.execute(
        """SELECT ta.*, w.name AS worker_name, w.tg_id, w.vk_id
           FROM task_assignments ta
           JOIN workers w ON ta.worker_id = w.id
           WHERE ta.task_id = ?""",
        (task_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_assignment_status(assignment_id: int, status: str):
    conn = get_conn()
    conn.execute(
        """UPDATE task_assignments
           SET status = ?, updated_at = datetime('now')
           WHERE id = ?""",
        (status, assignment_id),
    )
    conn.commit()
    conn.close()


def get_worker_active_tasks(worker_id: int) -> List[dict]:
    """Заявки исполнителя, которые ещё не закрыты."""
    conn = get_conn()
    rows = conn.execute(
        """SELECT t.*, ta.id AS assignment_id, ta.status AS assignment_status
           FROM tasks t
           JOIN task_assignments ta ON t.id = ta.task_id
           WHERE ta.worker_id = ? AND ta.status NOT IN ('done')
           ORDER BY t.scheduled_at""",
        (worker_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ─── Фото ───────────────────────────────────────────────────

def add_photo(task_id: int, worker_id: int, file_id: str) -> int:
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO photos (task_id, worker_id, file_id) VALUES (?, ?, ?)",
        (task_id, worker_id, file_id),
    )
    conn.commit()
    pid = cur.lastrowid
    conn.close()
    return pid


def get_task_photos(task_id: int) -> List[dict]:
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM photos WHERE task_id = ? ORDER BY created_at", (task_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
