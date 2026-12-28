
"""Gerenciamento e recuperação contextual de memórias."""
from pathlib import Path
import re
import threading
import unicodedata

from memory.database import Database


STOP_WORDS = {
    "a", "as", "o", "os", "um", "uma", "uns", "umas",
    "de", "do", "da", "dos", "das", "em", "no", "na",
    "nos", "nas", "por", "para", "com", "sem", "e", "ou",
    "que", "qual", "quais", "quem", "como", "quando",
    "onde", "me", "minha", "meu", "minhas", "meus",
    "eu", "voce", "voces", "isso", "esse", "essa",
    "este", "esta", "sobre", "ser", "ter", "fazer",
    "podemos", "pode", "quero", "gostaria",
}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(
        char for char in text
        if not unicodedata.combining(char)
    )
    return " ".join(text.split())


def tokenize(text: str) -> set[str]:
    normalized = normalize(text)
    words = re.findall(r"\b[a-z0-9_]+\b", normalized)
    return {word for word in words if word not in STOP_WORDS}


# Limite de texto de memórias enviado ao modelo (cabe no contexto de 4096).
MAX_PROMPT_CHARS = 3000
# Quantas memórias recentes usar quando nenhuma combina com a pergunta.
FALLBACK_RECENT = 5


class MemoryManager:
    def __init__(self, database: Database, prompt_limit: int = 50):
        self._db = database
        self.prompt_limit = prompt_limit
        self._write_lock = threading.Lock()

    def find(self, content: str) -> int | None:
        """Número da memória igual (ignorando acentos, maiúsculas e espaços)."""
        normalized = normalize(content)

        for memory_id, _, existing in self._db.get_memories_with_categories():
            if normalize(existing) == normalized:
                return memory_id

        return None

    def remember(
        self,
        content: str,
        category: str = "geral",
        importance: int = 1,
        source: str = "user",
    ) -> int:
        with self._write_lock:
            existing = self.find(content)
            if existing is not None:
                return existing
            return self._db.add_memory(
                content.strip(),
                category.strip().lower() or "geral",
                importance=importance,
                source=source,
            )

    def forget(self, memory_id: int) -> bool:
        return self._db.delete_memory(memory_id)

    def forget_and_activate_session(
        self, memory_id: int, new_session_id: str
    ) -> bool:
        """Apaga a memória e troca a sessão ativa em uma única transação."""
        return self._db.delete_memory_and_set_session(memory_id, new_session_id)

    def list_memories(self) -> list[tuple[int, str]]:
        return self._db.get_memories()

    def list_memories_with_categories(self) -> list[tuple[int, str, str]]:
        return self._db.get_memories_with_categories()

    def search(self, query: str, limit: int = 10) -> list[tuple[int, str, str]]:
        """Busca memórias por relevância de palavras-chave e categoria."""
        query_words = tokenize(query)
        if not query_words:
            return []

        scored: list[tuple[int, int, str, str]] = []
        for memory_id, category, content in self._db.get_memories_with_categories():
            overlap = query_words & tokenize(content)
            category_overlap = query_words & tokenize(category)
            score = len(overlap) * 3 + len(category_overlap) * 2
            if score > 0:
                scored.append((score, memory_id, category, content))

        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [(mid, cat, content) for _, mid, cat, content in scored[:limit]]

    def export_records(self) -> list[dict]:
        """Exporta memórias em formato estruturado para backup/revisão."""
        rows = self._db.get_memories_detailed()
        return [
            {
                "id": mid,
                "category": cat,
                "content": content,
                "importance": importance,
                "source": source,
                "created_at": created_at,
            }
            for mid, cat, content, importance, source, created_at in rows
        ]

    def backup(self, destination: Path | str) -> Path:
        return self._db.backup_to(destination)

    def health(self) -> dict:
        return self._db.health_check()

    def facts_for_prompt(self, query: str = "") -> list[str]:
        """Memórias para o modelo, por palavras-chave (não é busca semântica)."""
        facts, size = [], 0
        for fact in self._select_facts(query):
            size += len(fact)
            if size > MAX_PROMPT_CHARS and facts:
                break
            facts.append(fact)
        return facts

    def _select_facts(self, query: str) -> list[str]:
        memories = self._db.get_memories_detailed()

        if not memories:
            return []

        if not query.strip():
            return [
                content
                for _, _, content, _, _, _ in memories[-self.prompt_limit:]
            ]

        query_words = tokenize(query)

        if not query_words:
            return [
                content
                for _, _, content, _, _, _ in memories[-self.prompt_limit:]
            ]

        scored = []

        for memory_id, category, content, importance, _, _ in memories:
            content_words = tokenize(content)
            category_words = tokenize(category)

            overlap = query_words & content_words
            category_overlap = query_words & category_words

            score = (
                len(overlap) * 3
                + len(category_overlap) * 2
            )

            if score > 0:
                scored.append((score, importance, memory_id, content))

        if not scored:
            recent = memories[-min(FALLBACK_RECENT, self.prompt_limit):]
            return [content for _, _, content, _, _, _ in recent]

        scored.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)

        return [
            content
            for _, _, _, content in scored[:self.prompt_limit]
        ]

    def save_exchange(self, session_id: str, user_text: str, reply: str) -> None:
        self._db.add_exchange(session_id, user_text, reply)

    def activate_session(self, session_id: str) -> None:
        """Registra uma sessão como ativa para futuras inicializações."""
        self._db.set_active_session_id(session_id)

    def load_latest_conversation(
        self,
        limit: int = 40,
    ) -> tuple[str, list[dict[str, str]]]:
        """Recupera a sessão ativa, inclusive quando ainda está vazia."""
        session_id = self._db.get_or_create_active_session_id()
        messages = self._db.get_messages(session_id, limit)

        return session_id, messages
