# -*- coding: utf-8 -*-
"""ТРОЙКА · Слой хранения (SQLite). Все данные агента: возможности, продукты, продажи, журнал, настройки."""
import json
import os
import sqlite3
import threading
from datetime import datetime, date

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(BASE_DIR, "config.json"), encoding="utf-8") as f:
    CONFIG = json.load(f)

DB_PATH = os.path.join(BASE_DIR, CONFIG.get("db_file", "troika.db"))
PRODUCTS_DIR = os.path.join(BASE_DIR, CONFIG.get("products_dir", "products"))
DEFAULTS = CONFIG.get("defaults", {})


def resolve_path(path: str) -> str:
    """Относительный путь (products/x.pdf) -> абсолютный от корня проекта.
    Пусть база переносима между ноутбуком и VPS: пути хранятся относительные."""
    if not path:
        return path
    return path if os.path.isabs(path) else os.path.join(BASE_DIR, path)

_lock = threading.RLock()
_conn = None


def _get_conn() -> sqlite3.Connection:
    global _conn
    with _lock:
        if _conn is None:
            _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
            _conn.row_factory = sqlite3.Row
            _conn.execute("PRAGMA journal_mode=WAL")
        return _conn


def init_db():
    os.makedirs(PRODUCTS_DIR, exist_ok=True)
    c = _get_conn()
    with _lock:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS opportunities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                source TEXT,
                niche TEXT, title TEXT, audience TEXT, description TEXT,
                price_rub INTEGER, demand_score INTEGER, competition_score INTEGER,
                total_score REAL, status TEXT DEFAULT 'new'
            );
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                opportunity_id INTEGER,
                title TEXT, subtitle TEXT, description TEXT,
                price_rub INTEGER,
                content_json TEXT,
                file_path TEXT,
                tg_post TEXT,
                status TEXT DEFAULT 'draft',
                quality_score INTEGER,
                manager_notes TEXT,
                refine_count INTEGER DEFAULT 0,
                payment_link TEXT, payment_id TEXT,
                tg_message_id INTEGER,
                published_at TEXT, delivered INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                product_id INTEGER,
                payment_id TEXT, amount REAL,
                status TEXT DEFAULT 'pending',
                paid_at TEXT, delivered_at TEXT
            );
            CREATE TABLE IF NOT EXISTS journal (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                agent TEXT, level TEXT, message TEXT
            );
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY, value TEXT
            );
            """
        )
        c.commit()


# ---------------- журнал ----------------
def log(agent: str, message: str, level: str = "info"):
    c = _get_conn()
    with _lock:
        c.execute(
            "INSERT INTO journal (ts, agent, level, message) VALUES (?,?,?,?)",
            (now(), agent, level, message),
        )
        c.commit()


def journal(limit: int = 200):
    c = _get_conn()
    with _lock:
        rows = c.execute(
            "SELECT * FROM journal ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------- настройки ----------------
def get_setting(key: str, default: str = "") -> str:
    c = _get_conn()
    with _lock:
        row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    if row is not None and row["value"] != "":
        return row["value"]
    if row is not None:
        return ""  # пользователь явно очистил
    return str(DEFAULTS.get(key, default))


def set_setting(key: str, value: str):
    c = _get_conn()
    with _lock:
        c.execute(
            "INSERT INTO settings (key, value) VALUES (?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )
        c.commit()


def all_settings() -> dict:
    c = _get_conn()
    with _lock:
        rows = c.execute("SELECT key, value FROM settings").fetchall()
    data = {r["key"]: r["value"] for r in rows}
    for k, v in DEFAULTS.items():
        data.setdefault(k, v)
    return data


def flag(key: str) -> bool:
    return get_setting(key, "0").strip().lower() in ("1", "true", "yes", "да", "on")


def num(key: str, default: float) -> float:
    try:
        return float(get_setting(key, str(default)))
    except (TypeError, ValueError):
        return default


# ---------------- возможности (Скаут) ----------------
def add_opportunity(o: dict) -> int:
    c = _get_conn()
    with _lock:
        dup = c.execute(
            "SELECT id FROM opportunities WHERE title=? AND status!='rejected'",
            (o.get("title", ""),),
        ).fetchone()
        if dup:
            return -1
        cur = c.execute(
            "INSERT INTO opportunities (created_at, source, niche, title, audience,"
            " description, price_rub, demand_score, competition_score, total_score, status)"
            " VALUES (?,?,?,?,?,?,?,?,?,?, 'new')",
            (
                now(), o.get("source", "Скаут"), o.get("niche", ""), o.get("title", ""),
                o.get("audience", ""), o.get("description", ""),
                int(o.get("price_rub", 390)), int(o.get("demand_score", 5)),
                int(o.get("competition_score", 5)), float(o.get("total_score", 0)),
            ),
        )
        c.commit()
        return cur.lastrowid


def opportunities(status: str = None) -> list:
    c = _get_conn()
    with _lock:
        if status:
            rows = c.execute(
                "SELECT * FROM opportunities WHERE status=? ORDER BY total_score DESC",
                (status,),
            ).fetchall()
        else:
            rows = c.execute(
                "SELECT * FROM opportunities ORDER BY id DESC LIMIT 200"
            ).fetchall()
    return [dict(r) for r in rows]


def next_opportunity() -> dict | None:
    c = _get_conn()
    with _lock:
        used = {r["opportunity_id"] for r in c.execute(
            "SELECT opportunity_id FROM products").fetchall()}
        rows = c.execute(
            "SELECT * FROM opportunities WHERE status='new' ORDER BY total_score DESC"
        ).fetchall()
    for r in rows:
        if r["id"] not in used:
            return dict(r)
    return None


def mark_opportunity(opp_id: int, status: str):
    c = _get_conn()
    with _lock:
        c.execute("UPDATE opportunities SET status=? WHERE id=?", (status, opp_id))
        c.commit()


# ---------------- продукты (Фабрика/Менеджер) ----------------
def add_product(p: dict) -> int:
    c = _get_conn()
    with _lock:
        cur = c.execute(
            "INSERT INTO products (created_at, opportunity_id, title, subtitle, description,"
            " price_rub, content_json, file_path, tg_post, status, quality_score,"
            " manager_notes, refine_count)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,0)",
            (
                now(), p.get("opportunity_id"), p.get("title", ""), p.get("subtitle", ""),
                p.get("description", ""), int(p.get("price_rub", 390)),
                json.dumps(p.get("content", []), ensure_ascii=False),
                p.get("file_path", ""), p.get("tg_post", ""), p.get("status", "draft"),
                p.get("quality_score"), p.get("manager_notes", ""),
            ),
        )
        c.commit()
        return cur.lastrowid


def update_product(pid: int, **fields):
    if not fields:
        return
    keys = ",".join(f"{k}=?" for k in fields)
    c = _get_conn()
    with _lock:
        c.execute(f"UPDATE products SET {keys} WHERE id=?", (*fields.values(), pid))
        c.commit()


def products(status: str = None, pid: int = None) -> list:
    c = _get_conn()
    q = "SELECT * FROM products"
    args = []
    if status or pid:
        q += " WHERE " + " AND ".join(
            ("id=?" if pid else "1=1",) + (("status=?" if status else "1=1",))
        )
        if pid:
            args.append(pid)
        if status:
            args.append(status)
    with _lock:
        rows = c.execute(q + " ORDER BY id DESC", args).fetchall()
    return [dict(r) for r in rows]


def product_by_id(pid: int) -> dict | None:
    rows = products(pid=pid)
    return rows[0] if rows else None


def content_of(p: dict) -> list:
    try:
        return json.loads(p.get("content_json") or "[]")
    except json.JSONDecodeError:
        return []


def created_today() -> int:
    c = _get_conn()
    today = date.today().isoformat()
    with _lock:
        row = c.execute(
            "SELECT COUNT(*) AS n FROM products WHERE substr(created_at,1,10)=?", (today,)
        ).fetchone()
    return row["n"]


# ---------------- продажи (Кассир) ----------------
def add_sale(product_id: int, payment_id: str, amount: float) -> int:
    c = _get_conn()
    with _lock:
        cur = c.execute(
            "INSERT INTO sales (created_at, product_id, payment_id, amount, status)"
            " VALUES (?,?,?,?, 'pending')",
            (now(), product_id, payment_id, amount),
        )
        c.commit()
        return cur.lastrowid


def update_sale_by_payment(payment_id: str, **fields):
    keys = ",".join(f"{k}=?" for k in fields)
    c = _get_conn()
    with _lock:
        c.execute(f"UPDATE sales SET {keys} WHERE payment_id=?", (*fields.values(), payment_id))
        c.commit()


def pending_sales() -> list:
    c = _get_conn()
    with _lock:
        rows = c.execute("SELECT * FROM sales WHERE status='pending'").fetchall()
    return [dict(r) for r in rows]


def sales() -> list:
    c = _get_conn()
    with _lock:
        rows = c.execute("SELECT * FROM sales ORDER BY id DESC LIMIT 300").fetchall()
    return [dict(r) for r in rows]


def stats() -> dict:
    c = _get_conn()
    with _lock:
        opps = c.execute("SELECT COUNT(*) n FROM opportunities").fetchone()["n"]
        prods = c.execute("SELECT COUNT(*) n FROM products").fetchone()["n"]
        published = c.execute(
            "SELECT COUNT(*) n FROM products WHERE status='published'").fetchone()["n"]
        row = c.execute(
            "SELECT COUNT(*) n, COALESCE(SUM(amount),0) s FROM sales WHERE status='succeeded'"
        ).fetchone()
        pending = c.execute(
            "SELECT COUNT(*) n FROM sales WHERE status='pending'").fetchone()["n"]
    return {
        "opportunities": opps, "products": prods, "published": published,
        "sales": row["n"], "revenue": round(row["s"], 2), "pending_payments": pending,
    }


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
