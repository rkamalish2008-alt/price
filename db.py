"""
Database abstraction layer supporting SQLite (default) and MySQL via config.DB_BACKEND.
Provides unified query helpers, schema initialization, and alert evaluation.
"""

import os
import sqlite3
from datetime import datetime
from typing import Any, Iterable, Optional

import config

if config.DB_BACKEND == "mysql":
    import pymysql
    import pymysql.cursors


SQLITE_SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS stores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    website_url TEXT NOT NULL,
    badge_color TEXT NOT NULL DEFAULT '#1E3A8A'
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL,
    brand TEXT NOT NULL,
    image_url TEXT NOT NULL,
    description TEXT NOT NULL,
    advertised_original_price REAL NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
CREATE INDEX IF NOT EXISTS idx_products_name ON products(name);

CREATE TABLE IF NOT EXISTS price_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    store_id INTEGER NOT NULL,
    price REAL NOT NULL,
    recorded_at DATETIME NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_ph_product_date ON price_history(product_id, recorded_at);
CREATE INDEX IF NOT EXISTS idx_ph_product_store_date ON price_history(product_id, store_id, recorded_at);

CREATE TABLE IF NOT EXISTS watchlist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    saved_price REAL NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, product_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    target_price REAL NOT NULL,
    is_triggered INTEGER NOT NULL DEFAULT 0,
    triggered_at DATETIME NULL,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_alerts_user ON alerts(user_id, is_triggered, is_read);
"""


def get_connection():
    """Return a database connection for the configured backend."""
    if config.DB_BACKEND == "mysql":
        return pymysql.connect(
            host=config.MYSQL_CONFIG["host"],
            port=config.MYSQL_CONFIG["port"],
            user=config.MYSQL_CONFIG["user"],
            password=config.MYSQL_CONFIG["password"],
            database=config.MYSQL_CONFIG["database"],
            charset=config.MYSQL_CONFIG["charset"],
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=False,
        )
    db_dir = os.path.dirname(config.SQLITE_PATH)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    conn = sqlite3.connect(config.SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _adapt_sql(sql: str) -> str:
    """Convert `?` parameter placeholders to `%s` when running on MySQL."""
    if config.DB_BACKEND == "mysql":
        return sql.replace("?", "%s")
    return sql


def _normalize_row(row: Any) -> Optional[dict]:
    """Convert a sqlite3.Row or MySQL dict (including Decimal/datetime) into plain Python types."""
    if row is None:
        return None
    d = dict(row)
    for k, v in d.items():
        if hasattr(v, "quantize"):  # Decimal -> float
            d[k] = float(v)
    return d


def query_all(sql: str, params: Iterable[Any] = ()) -> list[dict]:
    """Execute a SELECT query and return all rows as a list of dicts."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(_adapt_sql(sql), tuple(params))
        rows = cur.fetchall()
        return [_normalize_row(r) for r in rows]
    finally:
        conn.close()


def query_one(sql: str, params: Iterable[Any] = ()) -> Optional[dict]:
    """Execute a SELECT query and return a single row dict or None."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(_adapt_sql(sql), tuple(params))
        row = cur.fetchone()
        return _normalize_row(row)
    finally:
        conn.close()


def execute_write(sql: str, params: Iterable[Any] = ()) -> int:
    """Execute an INSERT/UPDATE/DELETE statement and return lastrowid."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(_adapt_sql(sql), tuple(params))
        conn.commit()
        return cur.lastrowid or 0
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def execute_many(sql: str, rows: list[tuple]) -> None:
    """Bulk-insert or update rows in a single transaction."""
    if not rows:
        return
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.executemany(_adapt_sql(sql), rows)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create tables if they do not exist."""
    if config.DB_BACKEND == "mysql":
        # Ensure database exists first
        base_conn = pymysql.connect(
            host=config.MYSQL_CONFIG["host"],
            port=config.MYSQL_CONFIG["port"],
            user=config.MYSQL_CONFIG["user"],
            password=config.MYSQL_CONFIG["password"],
            charset=config.MYSQL_CONFIG["charset"],
        )
        try:
            with base_conn.cursor() as cur:
                cur.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{config.MYSQL_CONFIG['database']}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            base_conn.commit()
        finally:
            base_conn.close()

        conn = get_connection()
        try:
            schema_path = os.path.join(config.BASE_DIR, "schema.sql")
            with open(schema_path, "r", encoding="utf-8") as f:
                raw_sql = f.read()
            statements = [
                s.strip()
                for s in raw_sql.split(";")
                if s.strip() and not s.strip().startswith("--")
            ]
            with conn.cursor() as cur:
                for stmt in statements:
                    if stmt.upper().startswith(("CREATE DATABASE", "USE ")):
                        continue
                    cur.execute(stmt)
            conn.commit()
        finally:
            conn.close()
    else:
        conn = get_connection()
        try:
            conn.executescript(SQLITE_SCHEMA)
            conn.commit()
        finally:
            conn.close()


def get_latest_store_prices(product_id: int) -> list[dict]:
    """Return the most recent price at each store for a given product."""
    sql = """
        SELECT s.id AS store_id,
               s.name AS store_name,
               s.website_url,
               s.badge_color,
               ph.price,
               ph.recorded_at
        FROM stores s
        JOIN price_history ph ON ph.store_id = s.id
        WHERE ph.product_id = ?
          AND ph.id = (
              SELECT ph2.id
              FROM price_history ph2
              WHERE ph2.product_id = ? AND ph2.store_id = s.id
              ORDER BY ph2.recorded_at DESC, ph2.id DESC
              LIMIT 1
          )
        ORDER BY ph.price ASC
    """
    return query_all(sql, (product_id, product_id))


def check_and_trigger_alerts(product_id: Optional[int] = None) -> int:
    """
    Evaluate all untrigggered alerts against current lowest store prices.
    Returns the number of newly triggered alerts.
    """
    where_clause = "WHERE a.is_triggered = 0"
    params: list[Any] = []
    if product_id is not None:
        where_clause += " AND a.product_id = ?"
        params.append(product_id)

    active_alerts = query_all(f"SELECT a.id, a.product_id, a.target_price FROM alerts a {where_clause}", params)
    triggered_count = 0
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for alert in active_alerts:
        store_prices = get_latest_store_prices(alert["product_id"])
        if not store_prices:
            continue
        lowest_current = min(float(sp["price"]) for sp in store_prices)
        if lowest_current <= float(alert["target_price"]):
            execute_write(
                "UPDATE alerts SET is_triggered = 1, triggered_at = ? WHERE id = ?",
                (now_str, alert["id"]),
            )
            triggered_count += 1

    return triggered_count
