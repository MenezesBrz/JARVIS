"""Persistência em SQLite. Todo o SQL do projeto fica aqui."""
import sqlite3
import threading
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    category   TEXT NOT NULL DEFAULT 'geral',  -- preferencia, projeto, config...
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role       TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


class Database:
    def __init__(self, path: Path | str):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        # A trava permite usar a conexão a partir de outras threads com segurança.
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.executescript(SCHEMA)
        self._conn.execute("PRAGMA secure_delete = ON")

    def add_memory(self, content: str, category: str) -> int:
        with self._lock, self._conn:  # commit automático, rollback em caso de erro
            cursor = self._conn.execute(
                "INSERT INTO memories (content, category) VALUES (?, ?)", (content, category))
        return cursor.lastrowid

    def get_memories(self) -> list[tuple[int, str]]:
        with self._lock:
            return self._conn.execute("SELECT id, content FROM memories ORDER BY id").fetchall()

    def delete_memory(self, memory_id: int) -> bool:
        with self._lock, self._conn:
            cursor = self._conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        return cursor.rowcount > 0

    def add_exchange(self, session_id: str, user_text: str, reply: str) -> None:
        with self._lock, self._conn:
            self._conn.executemany(
                "INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
                [(session_id, "user", user_text), (session_id, "assistant", reply)])

    def close(self) -> None:
        with self._lock:
            self._conn.close()
