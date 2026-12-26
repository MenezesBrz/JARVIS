
"""Gerenciamento e recuperação contextual de memórias."""
import re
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


class MemoryManager:
    def __init__(self, database: Database, prompt_limit: int = 50):
        self._db = database
        self.prompt_limit = prompt_limit

    def remember(self, content: str, category: str = "geral") -> int:
        normalized = normalize(content)

        for memory_id, _, existing in self._db.get_memories_with_categories():
            if normalize(existing) == normalized:
                return memory_id

        return self._db.add_memory(content.strip(), category.strip().lower())

    def forget(self, memory_id: int) -> bool:
        return self._db.delete_memory(memory_id)

    def list_memories(self) -> list[tuple[int, str]]:
        return self._db.get_memories()

    def list_memories_with_categories(self) -> list[tuple[int, str, str]]:
        return self._db.get_memories_with_categories()

    def facts_for_prompt(self, query: str = "") -> list[str]:
        memories = self._db.get_memories_with_categories()

        if not memories:
            return []

        if not query.strip():
            return [
                content
                for _, _, content in memories[-self.prompt_limit:]
            ]

        query_words = tokenize(query)

        if not query_words:
            return [
                content
                for _, _, content in memories[-self.prompt_limit:]
            ]

        scored = []

        for memory_id, category, content in memories:
            content_words = tokenize(content)
            category_words = tokenize(category)

            overlap = query_words & content_words
            category_overlap = query_words & category_words

            score = (
                len(overlap) * 3
                + len(category_overlap) * 2
            )

            if score > 0:
                scored.append((score, memory_id, content))

        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)

        return [
            content
            for _, _, content in scored[:self.prompt_limit]
        ]

    def save_exchange(self, session_id: str, user_text: str, reply: str) -> None:
        self._db.add_exchange(session_id, user_text, reply)

    def load_latest_conversation(
        self,
        limit: int = 40,
    ) -> tuple[str | None, list[dict[str, str]]]:
        """Recupera a conversa mais recente."""
        session_id = self._db.get_latest_session_id()

        if session_id is None:
            return None, []

        messages = self._db.get_messages(session_id, limit)

        return session_id, messages    
