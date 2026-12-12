"""
Модели базы данных.
SQLite, без ORM.
"""

import sqlite3
from datetime import datetime
from typing import List, Optional

DB_NAME = "dispatcher.db"

def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db():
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

        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            notes TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS workers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            phone TEXT,
            tg_id TEXT,
            status TEXT NOT NULL DEFAULT 'offline',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER NOT NULL,
            client_id INTEGER,
            client_name TEXT NOT NULL,
            client_phone TEXT,
            address TEXT NOT NULL,
            service_type TEXT NOT NULL,
            scheduled_at TEXT NOT NULL,
            comment TEXT,
            is_recurring INTEGER DEFAULT 0,
            recurring_pattern TEXT,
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
                CHECK(status IN ('assigned', 'accepted', 'rejected', 'in_progress', 'done')),
            reject_reason TEXT,
            started_at TEXT,
            finished_at TEXT,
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
            category TEXT DEFAULT 'general',
            geo_lat REAL,
            geo_lon REAL,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
            FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE
        );
    """)
    conn.commit()
    conn.close()

# ─── Компании ───────────────────────────────────────────────
def create_company(name: str, tariff: str = "basic", dispatcher_tg_id: str = None, bot_token: str = None) -> int:
    limits = {"basic": {"workers": 10, "tasks": 500}, "pro": {"workers": 30, "tasks": 3000}}
    lim = limits[tariff]
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO companies (name, tariff, max_workers, max_tasks_per_month, bot_token, dispatcher_tg_id) VALUES (?, ?, ?, ?, ?, ?)",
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

def get_first_company() -> Optional[dict]:
    conn = get_conn()
    row = conn.execute("SELECT * FROM companies ORDER BY id LIMIT 1").fetchone()
    conn.close()
    return dict(row) if row else None

def is_dispatcher(company_id: int, tg_id: str) -> bool:
    company = get_company(company_id)
    if not company: return False
    return str(company.get("dispatcher_tg_id")) == str(tg_id)

# ─── Клиенты ────────────────────────────────────────────────
def add_client(company_id: int, name: str, phone: str, address: str, notes: str = None) -> int:
    conn = get_conn()
    cur = conn.execute("INSERT INTO clients (company_id, name, phone, address, notes) VALUES (?, ?, ?, ?, ?)",
                       (company_id, name, phone, address, notes))
    conn.commit()
    cid = cur.lastrowid
    conn.close()
    return cid

def get_clients(company_id: int) -> List[dict]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM clients WHERE company_id = ? ORDER BY name", (company_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

# ─── Исполнители ────────────────────────────────────────────
def add_worker(company_id: int, name: str, phone: str = None, tg_id: str = None) -> int:
    conn = get_conn()
    cur = conn.execute("INSERT INTO workers (company_id, name, phone, tg_id) VALUES (?, ?, ?, ?)", (company_id, name, phone, tg_id))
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

def get_worker(worker_id: int) -> Optional[dict]:
    conn = get_conn()
    row = conn.execute("SELECT * FROM workers WHERE id = ?", (worker_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

def get_worker_by_tg(tg_id: str) -> Optional[dict]:
    conn = get_conn()
    row = conn.execute("SELECT * FROM workers WHERE tg_id = ?", (tg_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

def link_worker_tg(worker_id: int, tg_id: str):
    conn = get_conn()
    conn.execute("UPDATE workers SET tg_id = ? WHERE id = ?", (tg_id, worker_id))
    conn.commit()
    conn.close()

def update_worker_status(worker_id: int, status: str):
    conn = get_conn()
    conn.execute("UPDATE workers SET status = ? WHERE id = ?", (status, worker_id))
    conn.commit()
    conn.close()

def get_worker_tasks_count(worker_id: int) -> int:
    conn = get_conn()
    row = conn.execute("SELECT COUNT(*) as cnt FROM task_assignments WHERE worker_id = ? AND status != 'done'", (worker_id,)).fetchone()
    conn.close()
    return row['cnt'] if row else 0

# ─── Заявки ─────────────────────────────────────────────────
def create_task(company_id: int, client_name: str, client_phone: str, address: str, service_type: str, scheduled_at: str, comment: str = None, client_id: int = None, created_by: int = None) -> int:
    conn = get_conn()
    cur = conn.execute(
        """INSERT INTO tasks
           (company_id, client_id, client_name, client_phone, address, service_type, scheduled_at, comment, created_by)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (company_id, client_id, client_name, client_phone, address, service_type, scheduled_at, comment, created_by),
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

def update_task_status(task_id: int, status: str):
    conn = get_conn()
    conn.execute("UPDATE tasks SET status = ? WHERE id = ?", (status, task_id))
    conn.commit()
    conn.close()

# ─── Назначения ─────────────────────────────────────────────
def assign_task(task_id: int, worker_id: int):
    conn = get_conn()
    conn.execute("INSERT INTO task_assignments (task_id, worker_id) VALUES (?, ?)", (task_id, worker_id))
    conn.execute("UPDATE tasks SET status = 'assigned' WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()

def get_assignments(task_id: int) -> List[dict]:
    conn = get_conn()
    rows = conn.execute(
        """SELECT ta.*, w.name AS worker_name, w.tg_id FROM task_assignments ta
           JOIN workers w ON ta.worker_id = w.id WHERE ta.task_id = ?""", (task_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def update_assignment_status(assignment_id: int, status: str, reject_reason: str = None):
    conn = get_conn()
    if status == 'accepted':
        conn.execute("UPDATE task_assignments SET status = ?, updated_at = datetime('now') WHERE id = ?", (status, assignment_id))
    elif status == 'rejected':
        conn.execute("UPDATE task_assignments SET status = ?, reject_reason = ?, updated_at = datetime('now') WHERE id = ?", (status, reject_reason, assignment_id))
    elif status == 'in_progress':
        conn.execute("UPDATE task_assignments SET status = ?, started_at = datetime('now'), updated_at = datetime('now') WHERE id = ?", (status, assignment_id))
    elif status == 'done':
        conn.execute("UPDATE task_assignments SET status = ?, finished_at = datetime('now'), updated_at = datetime('now') WHERE id = ?", (status, assignment_id))
    conn.commit()
    conn.close()

def get_worker_active_tasks(worker_id: int) -> List[dict]:
    conn = get_conn()
    rows = conn.execute(
        """SELECT t.*, ta.id AS assignment_id, ta.status AS assignment_status
           FROM tasks t JOIN task_assignments ta ON t.id = ta.task_id
           WHERE ta.worker_id = ? AND ta.status NOT IN ('done', 'rejected')
           ORDER BY t.scheduled_at ASC""", (worker_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

# ─── Фото ───────────────────────────────────────────────────
def add_photo(task_id: int, worker_id: int, file_id: str, category: str = 'general', geo_lat: float = None, geo_lon: float = None) -> int:
    conn = get_conn()
    cur = conn.execute("INSERT INTO photos (task_id, worker_id, file_id, category, geo_lat, geo_lon) VALUES (?, ?, ?, ?, ?, ?)",
                       (task_id, worker_id, file_id, category, geo_lat, geo_lon))
    conn.commit()
    pid = cur.lastrowid
    conn.close()
    return pid

def get_task_photos(task_id: int) -> List[dict]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM photos WHERE task_id = ? ORDER BY created_at", (task_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]
