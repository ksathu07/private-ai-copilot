"""SQLite database layer for persistent storage."""

import sqlite3
import logging
import json
from pathlib import Path
from datetime import datetime
from typing import Optional
from contextlib import contextmanager

logger = logging.getLogger(__name__)


class Database:
    """SQLite database manager."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database tables."""
        with self._connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    metadata TEXT DEFAULT '{}'
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    metadata TEXT DEFAULT '{}',
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS transcripts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    source TEXT NOT NULL,
                    speaker TEXT NOT NULL,
                    text TEXT NOT NULL,
                    confidence REAL DEFAULT 1.0,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    source TEXT NOT NULL,
                    question TEXT NOT NULL,
                    confidence REAL DEFAULT 0.5,
                    auto_answered INTEGER DEFAULT 0,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS answers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    question_id INTEGER NOT NULL,
                    answer TEXT NOT NULL,
                    model_used TEXT,
                    response_time_ms INTEGER,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id);
                CREATE INDEX IF NOT EXISTS idx_transcripts_session ON transcripts(session_id);
                CREATE INDEX IF NOT EXISTS idx_questions_session ON questions(session_id);
                CREATE INDEX IF NOT EXISTS idx_answers_question ON answers(question_id);
            """)
        logger.info("Database initialized: %s", self.db_path)

    @contextmanager
    def _connect(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # --- Settings ---

    def get_setting(self, key: str, default: str | None = None) -> str | None:
        """Get a setting value."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM settings WHERE key = ?", (key,)
            ).fetchone()
            return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        """Set a setting value."""
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                (key, value, datetime.now().isoformat())
            )

    # --- Sessions ---

    def create_session(self, name: str | None = None, metadata: dict | None = None) -> int:
        """Create a new session and return its ID."""
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO sessions (name, metadata) VALUES (?, ?)",
                (name, json.dumps(metadata or {}))
            )
            return cursor.lastrowid

    def get_session(self, session_id: int) -> dict | None:
        """Get session by ID."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
            if row:
                return dict(row)
            return None

    def get_current_session(self) -> int:
        """Get or create the current session."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM sessions ORDER BY updated_at DESC LIMIT 1"
            ).fetchone()
            if row:
                return row["id"]
            return self.create_session("New Session")

    def delete_session(self, session_id: int) -> None:
        """Delete a session and its related data."""
        with self._connect() as conn:
            conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM transcripts WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM questions WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))

    # --- Messages ---

    def add_message(self, session_id: int, role: str, content: str, metadata: dict | None = None) -> int:
        """Add a message to a session."""
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO messages (session_id, role, content, metadata) VALUES (?, ?, ?, ?)",
                (session_id, role, content, json.dumps(metadata or {}))
            )
            conn.execute(
                "UPDATE sessions SET updated_at = ? WHERE id = ?",
                (datetime.now().isoformat(), session_id)
            )
            return cursor.lastrowid

    def get_messages(self, session_id: int, limit: int = 100) -> list[dict]:
        """Get messages for a session."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM messages WHERE session_id = ? ORDER BY created_at DESC LIMIT ?",
                (session_id, limit)
            ).fetchall()
            return [dict(row) for row in reversed(rows)]

    # --- Transcripts ---

    def add_transcript(
        self, session_id: int, source: str, speaker: str, text: str, confidence: float = 1.0
    ) -> int:
        """Add a transcript entry."""
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO transcripts (session_id, source, speaker, text, confidence) VALUES (?, ?, ?, ?, ?)",
                (session_id, source, speaker, text, confidence)
            )
            return cursor.lastrowid

    def get_transcripts(self, session_id: int, limit: int = 100) -> list[dict]:
        """Get transcripts for a session."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM transcripts WHERE session_id = ? ORDER BY created_at DESC LIMIT ?",
                (session_id, limit)
            ).fetchall()
            return [dict(row) for row in reversed(rows)]

    # --- Questions ---

    def add_question(
        self, session_id: int, source: str, question: str, confidence: float = 0.5
    ) -> int:
        """Add a detected question."""
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO questions (session_id, source, question, confidence) VALUES (?, ?, ?, ?)",
                (session_id, source, question, confidence)
            )
            return cursor.lastrowid

    def mark_question_answered(self, question_id: int) -> None:
        """Mark a question as auto-answered."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE questions SET auto_answered = 1 WHERE id = ?", (question_id,)
            )

    # --- Answers ---

    def add_answer(
        self, question_id: int, answer: str, model_used: str | None = None,
        response_time_ms: int | None = None
    ) -> int:
        """Add an answer to a question."""
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO answers (question_id, answer, model_used, response_time_ms) VALUES (?, ?, ?, ?)",
                (question_id, answer, model_used, response_time_ms)
            )
            return cursor.lastrowid

    # --- Maintenance ---

    def clear_session_data(self, session_id: int) -> None:
        """Clear all data for a session."""
        with self._connect() as conn:
            conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM transcripts WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM questions WHERE session_id = ?", (session_id,))
            conn.execute(
                "DELETE FROM answers WHERE question_id IN (SELECT id FROM questions WHERE session_id = ?)",
                (session_id,)
            )

    def clear_all_data(self) -> None:
        """Clear all data from the database."""
        with self._connect() as conn:
            conn.execute("DELETE FROM answers")
            conn.execute("DELETE FROM questions")
            conn.execute("DELETE FROM transcripts")
            conn.execute("DELETE FROM messages")
            conn.execute("DELETE FROM sessions")

    def delete_database(self) -> None:
        """Delete the database file entirely."""
        if self.db_path.exists():
            self.db_path.unlink()
            logger.info("Database deleted: %s", self.db_path)
