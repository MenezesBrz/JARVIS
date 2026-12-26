
"""Persistência em SQLite. Todo o SQL do projeto fica aqui."""
import sqlite3
import threading
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    category   TEXT NOT NULL DEFAULT 'geral',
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

CREATE INDEX IF NOT EXISTS idx_memories_category
ON memories(category);

CREATE INDEX IF NOT EXISTS idx_messages_session
ON messages(session_id, id);
"""


class Database:
    def __init__(self, path: Path | str):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)

        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.executescript(SCHEMA)
        self._conn.execute("PRAGMA secure_delete = ON")

    def add_memory(self, content: str, category: str = "geral") -> int:
        with self._lock, self._conn:
            cursor = self._conn.execute(
                """
                INSERT INTO memories (content, category)
                VALUES (?, ?)
                """,
                (content, category),
            )
        return cursor.lastrowid

    def get_memories(self) -> list[tuple[int, str]]:
        with self._lock:
            return self._conn.execute(
                "SELECT id, content FROM memories ORDER BY id"
            ).fetchall()

    def get_memories_with_categories(self) -> list[tuple[int, str, str]]:
        with self._lock:
            return self._conn.execute(
                """
                SELECT id, category, content
                FROM memories
                ORDER BY id
                """
            ).fetchall()

    def delete_memory(self, memory_id: int) -> bool:
        with self._lock, self._conn:
            cursor = self._conn.execute(
                "DELETE FROM memories WHERE id = ?",
                (memory_id,),
            )
        return cursor.rowcount > 0

    def add_exchange(self, session_id: str, user_text: str, reply: str) -> None:
        with self._lock, self._conn:
            self._conn.executemany(
                """
                INSERT INTO messages (session_id, role, content)
                VALUES (?, ?, ?)
                """,
                [
                    (session_id, "user", user_text),
                    (session_id, "assistant", reply),
                ],
            )
     
    def get_latest_session_id(self) -> str | None:
        """Retorna o identificador da sessão com a mensagem mais recente."""
        with self._lock:
            row = self._conn.execute(
                """
                SELECT session_id
                FROM messages
                ORDER BY id DESC
                LIMIT 1
                """
            ).fetchone()

        return row[0] if row else None

    def get_messages(
        self,
        session_id: str,
        limit: int = 40,
    ) -> list[dict[str, str]]:
        """Recupera as últimas mensagens de uma sessão em ordem cronológica."""
        if limit <= 0:
            return []

        with self._lock:
            rows = self._conn.execute(
                """
                SELECT role, content
                FROM messages
                WHERE session_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()

        rows.reverse()

        return [
            {"role": role, "content": content}
            for role, content in rows
        ]    

    def close(self) -> None:
        with self._lock:
            self._conn.close()
