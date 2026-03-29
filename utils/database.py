"""
utils/database.py — SQLite setup and query helpers.
"""

import sqlite3
import os
import pandas as pd
from config import DB_PATH


def get_connection() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    return sqlite3.connect(DB_PATH)


def init_db():
    """Create tables if they do not exist."""
    with get_connection() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS spend_logs (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp     TEXT    NOT NULL,
            provider      TEXT    NOT NULL,
            model         TEXT    NOT NULL,
            team          TEXT,
            use_case      TEXT,
            input_tokens  INTEGER DEFAULT 0,
            output_tokens INTEGER DEFAULT 0,
            cost_usd      REAL    DEFAULT 0.0,
            request_id    TEXT,
            created_at    TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS anomalies (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            detected_at   TEXT    DEFAULT (datetime('now')),
            period        TEXT,
            provider      TEXT,
            model         TEXT,
            team          TEXT,
            metric        TEXT,
            actual_value  REAL,
            expected_value REAL,
            z_score       REAL,
            severity      TEXT,
            root_cause    TEXT,
            recommendation TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_spend_timestamp ON spend_logs(timestamp);
        CREATE INDEX IF NOT EXISTS idx_spend_provider  ON spend_logs(provider);
        CREATE INDEX IF NOT EXISTS idx_spend_team      ON spend_logs(team);
        """)


def fetch_spend_df(days: int = 30) -> pd.DataFrame:
    """Return spend logs for the last N days as a DataFrame."""
    query = """
        SELECT *
        FROM   spend_logs
        WHERE  timestamp >= datetime('now', :offset)
        ORDER  BY timestamp ASC
    """
    with get_connection() as conn:
        return pd.read_sql_query(query, conn, params={"offset": f"-{days} days"})


def fetch_anomalies_df(limit: int = 100) -> pd.DataFrame:
    query = """
        SELECT * FROM anomalies
        ORDER  BY detected_at DESC
        LIMIT  :limit
    """
    with get_connection() as conn:
        return pd.read_sql_query(query, conn, params={"limit": limit})


def insert_anomaly(record: dict):
    cols   = ", ".join(record.keys())
    placeholders = ", ".join(f":{k}" for k in record.keys())
    with get_connection() as conn:
        conn.execute(f"INSERT INTO anomalies ({cols}) VALUES ({placeholders})", record)
