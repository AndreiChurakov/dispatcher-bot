"""
Модели базы данных.
PostgreSQL (Supabase), без ORM.
"""

import os
import psycopg
from psycopg.rows import dict_row
from typing import List, Optional

# Берем строку подключения из переменной окружения
DATABASE_URL = os.getenv("DATABASE_URL")

def get_conn():
    conn = psycopg.connect(DATABASE_URL, row_factory=dict_row)
    return conn

def init_db():
    """Создать таблицы, если их нет (синтаксис PostgreSQL)."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS companies (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            tariff TEXT NOT NULL DEFAULT 'basic' CHECK(tariff IN ('basic', 'pro', 'business')),
            max_workers INTEGER NOT NULL DEFAULT 5,
            max_tasks_per_month INTEGER NOT NULL DEFAULT 150,
            bot_token TEXT,
            dispatcher_tg_id TEXT,
            paid_until DATE,
            last_payment_date TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS clients (
            id SERIAL PRIMARY KEY,
            company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS workers (
            id SERIAL PRIMARY KEY,
            company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            phone TEXT,
            tg_id TEXT,
            status TEXT NOT NULL DEFAULT 'offline',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS tasks (
            id SERIAL PRIMARY KEY,
            company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
            client_id INTEGER REFERENCES clients(id),
            client_name TEXT NOT NULL,
            client_phone TEXT,
            address TEXT NOT NULL,
            service_type TEXT NOT NULL,
            scheduled_at TEXT NOT NULL,
            comment TEXT,
            is_recurring INTEGER DEFAULT 0,
            recurring_pattern TEXT,
            status TEXT NOT NULL DEFAULT 'new'
                CHECK(status IN ('new', 'assigned', 'accepted', 'in_progress', 'done', 'cancelled', 'paid')),
            created_by INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS task_assignments (
            id SERIAL PRIMARY KEY,
            task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            worker_id INTEGER NOT NULL REFERENCES workers(id) ON DELETE CASCADE,
            status TEXT NOT NULL DEFAULT 'assigned'
                CHECK(status IN ('assigned', 'accepted', 'rejected', 'in_progress', 'done')),
            reject_reason TEXT,
            started_at TIMESTAMP,
            finished_at TIMESTAMP,
            assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS photos (
            id SERIAL PRIMARY KEY,
            task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            worker_id INTEGER NOT NULL REFERENCES workers(id) ON DELETE CASCADE,
            file_id TEXT NOT NULL,
            category TEXT DEFAULT 'general',
            geo_lat REAL,
            geo_lon REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    conn.commit()
    cur.close()
    conn.close()

# ─── Компании ───────────────────────────────────────────────
def create_company(name: str, tariff: str = "basic", dispatcher_tg_id: str = None, bot_token: str = None) -> int:
    # Настройки лимитов для каждого тарифа
    limits = {
        "basic": {"workers": 5, "tasks": 150},
        "pro": {"workers": 10, "tasks": 500},
        "business": {"workers": 25, "tasks": 1500}
    }
    lim = limits.get(tariff, limits["basic"])
    
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO companies (name, tariff, max_workers, max_tasks_per_month, bot_token, dispatcher_tg_id) VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
        (name, tariff, lim["workers"], lim["tasks"], bot_token, dispatcher_tg_id),
    )
    cid = cur.fetchone()["id"]
    conn.commit()
    cur.close()
    conn.close()
    return cid

def get_company(company_id: int) -> Optional[dict]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM companies WHERE id = %s", (company_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    return dict(row) if row else None

def get_first_company() -> Optional[dict]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM companies ORDER BY id LIMIT 1")
    row = cur.fetchone()
    cur.close()
    conn.close()
    return dict(row) if row else None

def is_dispatcher(company_id: int, tg_id: str) -> bool:
    company = get_company(company_id)
    if not company: return False
    return str(company.get("dispatcher_tg_id")) == str(tg_id)

def update_company_tariff(company_id: int, tariff: str):
    limits = {"basic": {"workers": 5, "tasks": 150}, "pro": {"workers": 10, "tasks": 500}, "business": {"workers": 25, "tasks": 1500}}
    lim = limits.get(tariff, limits["basic"])
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "UPDATE companies SET tariff = %s, max_workers = %s, max_tasks_per_month = %s WHERE id = %s",
        (tariff, lim["workers"], lim["tasks"], company_id),
    )
    conn.commit()
    cur.close()
    conn.close()

# ─── Клиенты ────────────────────────────────────────────────
def add_client(company_id: int, name: str, phone: str, address: str, notes: str = None) -> int:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("INSERT INTO clients (company_id, name, phone, address, notes) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                (company_id, name, phone, address, notes))
    cid = cur.fetchone()["id"]
    conn.commit()
    cur.close()
    conn.close()
    return cid

def get_clients(company_id: int) -> List[dict]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM clients WHERE company_id = %s ORDER BY name", (company_id,))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return [dict(r) for r in rows]

# ─── Исполнители ────────────────────────────────────────────
def add_worker(company_id: int, name: str, phone: str = None, tg_id: str = None) -> int:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("INSERT INTO workers (company_id, name, phone, tg_id) VALUES (%s, %s, %s, %s) RETURNING id", (company_id, name, phone, tg_id))
    wid = cur.fetchone()["id"]
    conn.commit()
    cur.close()
    conn.close()
    return wid

def get_workers(company_id: int, active_only: bool = True) -> List[dict]:
    conn = get_conn()
    cur = conn.cursor()
    q = "SELECT * FROM workers WHERE company_id = %s"
    params = [company_id]
    if active_only:
        q += " AND is_active = 1"
    cur.execute(q, tuple(params))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return [dict(r) for r in rows]

def get_workers_count(company_id: int) -> int:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) as cnt FROM workers WHERE company_id = %s AND is_active = 1", (company_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    return row['cnt'] if row else 0

def get_worker(worker_id: int) -> Optional[dict]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM workers WHERE id = %s", (worker_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    return dict(row) if row else None

def get_worker_by_tg(tg_id: str) -> Optional[dict]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM workers WHERE tg_id = %s", (tg_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    return dict(row) if row else None

def link_worker_tg(worker_id: int, tg_id: str):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE workers SET tg_id = %s WHERE id = %s", (tg_id, worker_id))
    conn.commit()
    cur.close()
    conn.close()

def update_worker_status(worker_id: int, status: str):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE workers SET status = %s WHERE id = %s", (status, worker_id))
    conn.commit()
    cur.close()
    conn.close()

def get_worker_tasks_count(worker_id: int) -> int:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) as cnt FROM task_assignments WHERE worker_id = %s AND status != 'done'", (worker_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    return row['cnt'] if row else 0

# ─── Заявки ─────────────────────────────────────────────────
def create_task(company_id: int, client_name: str, client_phone: str, address: str, service_type: str, scheduled_at: str, comment: str = None, client_id: int = None, created_by: int = None) -> int:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO tasks
           (company_id, client_id, client_name, client_phone, address, service_type, scheduled_at, comment, created_by)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        (company_id, client_id, client_name, client_phone, address, service_type, scheduled_at, comment, created_by),
    )
    tid = cur.fetchone()["id"]
    conn.commit()
    cur.close()
    conn.close()
    return tid

def get_task(task_id: int) -> Optional[dict]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM tasks WHERE id = %s", (task_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    return dict(row) if row else None

# ─── Назначения ─────────────────────────────────────────────
def assign_task(task_id: int, worker_id: int):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("INSERT INTO task_assignments (task_id, worker_id) VALUES (%s, %s)", (task_id, worker_id))
    cur.execute("UPDATE tasks SET status = 'assigned' WHERE id = %s", (task_id,))
    conn.commit()
    cur.close()
    conn.close()

def get_assignments(task_id: int) -> List[dict]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """SELECT ta.*, w.name AS worker_name, w.tg_id FROM task_assignments ta
           JOIN workers w ON ta.worker_id = w.id WHERE ta.task_id = %s""", (task_id,),
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return [dict(r) for r in rows]

def update_assignment_status(assignment_id: int, status: str, reject_reason: str = None):
    conn = get_conn()
    cur = conn.cursor()
    if status == 'accepted':
        cur.execute("UPDATE task_assignments SET status = %s, updated_at = NOW() WHERE id = %s", (status, assignment_id))
    elif status == 'rejected':
        cur.execute("UPDATE task_assignments SET status = %s, reject_reason = %s, updated_at = NOW() WHERE id = %s", (status, reject_reason, assignment_id))
    elif status == 'in_progress':
        cur.execute("UPDATE task_assignments SET status = %s, started_at = NOW(), updated_at = NOW() WHERE id = %s", (status, assignment_id))
    elif status == 'done':
        cur.execute("UPDATE task_assignments SET status = %s, finished_at = NOW(), updated_at = NOW() WHERE id = %s", (status, assignment_id))
    conn.commit()
    cur.close()
    conn.close()

def get_worker_active_tasks(worker_id: int) -> List[dict]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """SELECT t.*, ta.id AS assignment_id, ta.status AS assignment_status
           FROM tasks t JOIN task_assignments ta ON t.id = ta.task_id
           WHERE ta.worker_id = %s AND ta.status NOT IN ('done', 'rejected')
           ORDER BY t.scheduled_at ASC""", (worker_id,),
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return [dict(r) for r in rows]

# ─── Фото ───────────────────────────────────────────────────
def add_photo(task_id: int, worker_id: int, file_id: str, category: str = 'general', geo_lat: float = None, geo_lon: float = None) -> int:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("INSERT INTO photos (task_id, worker_id, file_id, category, geo_lat, geo_lon) VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
                (task_id, worker_id, file_id, category, geo_lat, geo_lon))
    pid = cur.fetchone()["id"]
    conn.commit()
    cur.close()
    conn.close()
    return pid

def get_task_photos(task_id: int) -> List[dict]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM photos WHERE task_id = %s ORDER BY created_at", (task_id,))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return [dict(r) for r in rows]
