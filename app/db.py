"""Very small SQLite layer that keeps a record of every generated document."""

import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "documents.db"


def get_connection(db_path=None):
    conn = sqlite3.connect(db_path or DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path=None):
    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                applicant_name TEXT NOT NULL,
                file_path TEXT NOT NULL,
                total_amount REAL NOT NULL,
                created_at TEXT NOT NULL,
                application_date TEXT
            )
            """
        )
        # Automatic schema migration for legacy databases missing application_date
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(documents)").fetchall()
        }
        if "application_date" not in columns:
            conn.execute("ALTER TABLE documents ADD COLUMN application_date TEXT")

        # Backfill any rows where application_date is NULL using the date part of created_at
        conn.execute(
            """
            UPDATE documents
            SET application_date = substr(created_at, 1, 10)
            WHERE application_date IS NULL OR trim(application_date) = ''
            """
        )
        conn.commit()
    finally:
        conn.close()


def save_document(applicant_name, file_path, total_amount, application_date=None, db_path=None):
    """Insert a record and return its new id."""
    now = datetime.now()
    app_date = application_date or now.strftime("%Y-%m-%d")
    conn = get_connection(db_path)
    try:
        cur = conn.execute(
            "INSERT INTO documents (applicant_name, file_path, total_amount, created_at, application_date) "
            "VALUES (?, ?, ?, ?, ?)",
            (applicant_name, file_path, total_amount, now.isoformat(), app_date),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def list_documents(db_path=None):
    """Return all document records, newest first."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute("SELECT * FROM documents ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def search_documents(name, db_path=None):
    """Return records whose applicant name contains `name` (case-insensitive)."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT * FROM documents WHERE applicant_name LIKE ? ORDER BY id DESC",
            (f"%{name}%",),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_document(doc_id, db_path=None):
    conn = get_connection(db_path)
    try:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_monthly_report(year: int, db_path=None):
    """Aggregate document counts and total amounts by month in SQL for a given year."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """
            SELECT
                substr(application_date, 1, 7) AS month,
                COUNT(*) AS document_count,
                ROUND(SUM(total_amount), 2) AS total_amount
            FROM documents
            WHERE substr(application_date, 1, 4) = ?
            GROUP BY substr(application_date, 1, 7)
            ORDER BY month ASC
            """,
            (f"{int(year):04d}",),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
