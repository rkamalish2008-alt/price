"""Unified database layer supporting SQLite (default) and MySQL.

Switching between SQLite and MySQL requires only changing Config.DB_BACKEND
in config.py (or setting DB_BACKEND=mysql).
"""

import os
import sqlite3
from contextlib import contextmanager
from decimal import Decimal
from datetime import datetime
from config import BASE_DIR, Config

try:
    import mysql.connector
except ImportError:  # Optional until DB_BACKEND == "mysql"
    mysql = None


SQLITE_SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    brand TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    image_url TEXT NOT NULL,
    advertised_original_price REAL NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
CREATE INDEX IF NOT EXISTS idx_products_name ON products(name);

CREATE TABLE IF NOT EXISTS stores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    website_url TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS price_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    store_id INTEGER NOT NULL,
    price REAL NOT NULL,
    recorded_at TEXT NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_ph_product_date ON price_history(product_id, recorded_at);
CREATE INDEX IF NOT EXISTS idx_ph_product_store_date ON price_history(product_id, store_id, recorded_at);
CREATE INDEX IF NOT EXISTS idx_ph_store_date ON price_history(store_id, recorded_at);

CREATE TABLE IF NOT EXISTS watchlist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    added_price REAL NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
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
    is_read INTEGER NOT NULL DEFAULT 0,
    triggered_at TEXT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_alerts_user ON alerts(user_id, is_triggered);
"""


def _normalize_row(row):
    """Convert database row values into clean Python primitives (float/str/int)."""
    if row is None:
        return None
    normalized = {}
    for key, val in dict(row).items():
        if isinstance(val, Decimal):
            normalized[key] = float(val)
        elif isinstance(val, datetime):
            normalized[key] = val.strftime("%Y-%m-%d %H:%M:%S")
        else:
            normalized[key] = val
    return normalized


def _adapt_query(sql):
    """Translate '?' placeholders to '%s' when running against MySQL."""
    if Config.DB_BACKEND == "mysql":
        return sql.replace("?", "%s")
    return sql


@contextmanager
def get_connection():
    """Yield an active database connection and commit/rollback safely."""
    backend = Config.DB_BACKEND
    if backend == "mysql":
        if mysql is None:
            raise RuntimeError(
                "mysql-connector-python is required when DB_BACKEND='mysql'. "
                "Install it with: pip install mysql-connector-python"
            )
        conn = mysql.connector.connect(**Config.MYSQL_CONFIG)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    elif backend == "sqlite":
        conn = sqlite3.connect(Config.SQLITE_PATH)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    else:
        raise ValueError(f"Unsupported DB_BACKEND '{backend}'. Use 'sqlite' or 'mysql'.")


def init_db():
    """Initialize all database tables for the configured backend."""
    if Config.DB_BACKEND == "sqlite":
        with get_connection() as conn:
            conn.executescript(SQLITE_SCHEMA)
    elif Config.DB_BACKEND == "mysql":
        # Read schema.sql statements (skipping CREATE DATABASE / USE if DB already configured)
        schema_path = os.path.join(BASE_DIR, "schema.sql")
        with open(schema_path, "r", encoding="utf-8") as f:
            raw_sql = f.read()
        statements = [s.strip() for s in raw_sql.split(";") if s.strip()]
        with get_connection() as conn:
            cursor = conn.cursor()
            for stmt in statements:
                upper = stmt.upper()
                if upper.startswith("CREATE DATABASE") or upper.startswith("USE "):
                    continue
                cursor.execute(stmt)
            cursor.close()


def query_all(sql, params=()):
    """Execute a SELECT query and return a list of normalized dictionaries."""
    adapted = _adapt_query(sql)
    with get_connection() as conn:
        if Config.DB_BACKEND == "mysql":
            cursor = conn.cursor(dictionary=True)
            cursor.execute(adapted, params)
            rows = [_normalize_row(r) for r in cursor.fetchall()]
            cursor.close()
            return rows
        else:
            cursor = conn.execute(adapted, params)
            return [_normalize_row(r) for r in cursor.fetchall()]


def query_one(sql, params=()):
    """Execute a SELECT query and return a single normalized dictionary or None."""
    adapted = _adapt_query(sql)
    with get_connection() as conn:
        if Config.DB_BACKEND == "mysql":
            cursor = conn.cursor(dictionary=True)
            cursor.execute(adapted, params)
            row = _normalize_row(cursor.fetchone())
            cursor.close()
            return row
        else:
            cursor = conn.execute(adapted, params)
            return _normalize_row(cursor.fetchone())


def execute_write(sql, params=()):
    """Execute an INSERT, UPDATE, or DELETE statement and return lastrowid."""
    adapted = _adapt_query(sql)
    with get_connection() as conn:
        if Config.DB_BACKEND == "mysql":
            cursor = conn.cursor()
            cursor.execute(adapted, params)
            last_id = cursor.lastrowid
            cursor.close()
            return last_id
        else:
            cursor = conn.execute(adapted, params)
            return cursor.lastrowid


def execute_many(sql, seq_of_params):
    """Execute a batch INSERT/UPDATE efficiently."""
    adapted = _adapt_query(sql)
    with get_connection() as conn:
        if Config.DB_BACKEND == "mysql":
            cursor = conn.cursor()
            cursor.executemany(adapted, seq_of_params)
            cursor.close()
        else:
            conn.executemany(adapted, seq_of_params)
