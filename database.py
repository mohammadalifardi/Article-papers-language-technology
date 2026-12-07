
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_DIR = BASE_DIR / "instance"
DB_PATH = DB_DIR / "translations.db"


def get_connection():
    DB_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS translations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_text TEXT NOT NULL,
                translated_text TEXT NOT NULL,
                source_lang TEXT NOT NULL,
                target_lang TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS glossary (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_term TEXT NOT NULL,
                translated_term TEXT NOT NULL,
                source_lang TEXT NOT NULL,
                target_lang TEXT NOT NULL,
                approved INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(source_term, source_lang, target_lang)
            )
        """)


def save_translation(source_text, translated_text, source_lang, target_lang):
    with get_connection() as conn:
        cursor = conn.execute("""
            INSERT INTO translations (
                source_text, translated_text, source_lang, target_lang
            )
            VALUES (?, ?, ?, ?)
        """, (source_text, translated_text, source_lang, target_lang))
        return cursor.lastrowid


def search_translations(query="", limit=100):
    query = query.strip()
    limit = max(1, min(int(limit), 500))

    with get_connection() as conn:
        if query:
            pattern = f"%{query}%"
            rows = conn.execute("""
                SELECT * FROM translations
                WHERE source_text LIKE ?
                   OR translated_text LIKE ?
                ORDER BY id DESC
                LIMIT ?
            """, (pattern, pattern, limit)).fetchall()
        else:
            rows = conn.execute("""
                SELECT * FROM translations
                ORDER BY id DESC
                LIMIT ?
            """, (limit,)).fetchall()

        return [dict(row) for row in rows]


def count_translations():
    with get_connection() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS total FROM translations"
        ).fetchone()
        return row["total"]


def get_approved_glossary(source_lang, target_lang):
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT source_term, translated_term
            FROM glossary
            WHERE source_lang = ?
              AND target_lang = ?
              AND approved = 1
            ORDER BY id
        """, (source_lang, target_lang)).fetchall()

        return {
            row["source_term"]: row["translated_term"]
            for row in rows
        }


def add_glossary_term(source_term, translated_term, source_lang, target_lang):
    source_term = source_term.strip()
    translated_term = translated_term.strip()

    if not source_term or not translated_term:
        raise ValueError("اصطلاح و معادل آن نباید خالی باشند.")

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO glossary (
                source_term, translated_term, source_lang, target_lang, approved
            )
            VALUES (?, ?, ?, ?, 1)
            ON CONFLICT(source_term, source_lang, target_lang)
            DO UPDATE SET
                translated_term = excluded.translated_term,
                approved = 1
        """, (source_term, translated_term, source_lang, target_lang))


def delete_glossary_term(term_id):
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM glossary WHERE id = ?",
            (term_id,)
        )
        return cursor.rowcount > 0
