"""Regras de memória. Na V1 só se memoriza o que o usuário pede."""
from memory.database import Database


class MemoryManager:
    def __init__(self, database: Database, prompt_limit: int = 50):
        self._db = database
        self.prompt_limit = prompt_limit

    def remember(self, content: str, category: str = "geral") -> int:
        return self._db.add_memory(content, category)

    def forget(self, memory_id: int) -> bool:
        return self._db.delete_memory(memory_id)

    def list_memories(self) -> list[tuple[int, str]]:
        return self._db.get_memories()

    def facts_for_prompt(self) -> list[str]:
        # Fase 3: trocar "as mais recentes" por busca por relevância.
        return [content for _, content in self._db.get_memories()[-self.prompt_limit:]]

    def save_exchange(self, session_id: str, user_text: str, reply: str) -> None:
        self._db.add_exchange(session_id, user_text, reply)
