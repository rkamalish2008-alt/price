"""
Application configuration for Price History Tracker.
Switch DB_BACKEND between "sqlite" and "mysql" to change the database engine.
"""

import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))

# Single configuration switch: "sqlite" or "mysql"
DB_BACKEND = os.environ.get("DB_BACKEND", "sqlite").lower()

# SQLite configuration (Vercel serverless only allows writes inside /tmp)
DEFAULT_SQLITE_PATH = (
    "/tmp/price_tracker.db" if IS_VERCEL else os.path.join(BASE_DIR, "price_tracker.db")
)
SQLITE_PATH = os.environ.get("SQLITE_PATH", DEFAULT_SQLITE_PATH)

# MySQL configuration (used when DB_BACKEND == "mysql")
MYSQL_CONFIG = {
    "host": os.environ.get("MYSQL_HOST", "localhost"),
    "port": int(os.environ.get("MYSQL_PORT", 3306)),
    "user": os.environ.get("MYSQL_USER", "root"),
    "password": os.environ.get("MYSQL_PASSWORD", ""),
    "database": os.environ.get("MYSQL_DATABASE", "price_tracker"),
    "charset": "utf8mb4",
}

# Flask session secret key
SECRET_KEY = os.environ.get("SECRET_KEY", "price-history-tracker-dev-secret-change-in-prod")
