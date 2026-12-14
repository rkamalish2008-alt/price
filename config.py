"""Application configuration for Price History Tracker.

Switch between SQLite and MySQL by changing the single DB_BACKEND value below
(or setting the DB_BACKEND environment variable to "mysql" or "sqlite").
"""

import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    """Central configuration object loaded by Flask and database utilities."""

    # -------------------------------------------------------------------------
    # SINGLE CONFIG SWITCH: Change "sqlite" to "mysql" to use MySQL instead.
    # -------------------------------------------------------------------------
    DB_BACKEND = os.getenv("DB_BACKEND", "sqlite").lower()

    # SQLite configuration (default when MySQL is not installed locally)
    SQLITE_PATH = os.getenv("SQLITE_PATH", os.path.join(BASE_DIR, "price_tracker.db"))

    # MySQL configuration (used when DB_BACKEND == "mysql")
    MYSQL_CONFIG = {
        "host": os.getenv("MYSQL_HOST", "localhost"),
        "port": int(os.getenv("MYSQL_PORT", "3306")),
        "user": os.getenv("MYSQL_USER", "root"),
        "password": os.getenv("MYSQL_PASSWORD", ""),
        "database": os.getenv("MYSQL_DATABASE", "price_history_tracker"),
    }

    # Flask session secret key (override in production via SECRET_KEY env var)
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-price-history-tracker-secret-key-change-me")

    # Application branding
    APP_NAME = "Price History Tracker"
    APP_TAGLINE = "Shop Smart. Save More. Buy with Confidence."
