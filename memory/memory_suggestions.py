
"""Gerenciamento de sugestões temporárias de memória."""

from dataclasses import dataclass

from memory.memory_manager import MemoryManager


@dataclass(frozen=True)
class MemorySuggestion:
    """Representa uma informação aguardando confirmação."""

    content: str
    category: str = "geral"


class MemorySuggestions:
    """Gerencia sugestões sem salvá-las automaticamente."""

    def __init__(self, memory: MemoryManager):
        self._memory = memory
        self._pending: MemorySuggestion | None = None

    def suggest(
        self,
        content: str,
        category: str = "geral",
    ) -> bool:
        """Registra uma sugestão, sem gravá-la no banco."""

        content = content.strip()
        category = category.strip().lower()

        if not content:
            return False

        if self._pending is not None:
            return False

        self._pending = MemorySuggestion(
            content=content,
            category=category or "geral",
        )

        return True

    def pending(self) -> MemorySuggestion | None:
        """Retorna a sugestão atual, se existir."""

        return self._pending

    def confirm(self) -> int | None:
        """Confirma e salva a sugestão pendente."""

        if self._pending is None:
            return None

        suggestion = self._pending

        memory_id = self._memory.remember(
            suggestion.content,
            suggestion.category,
        )

        self._pending = None

        return memory_id

    def cancel(self) -> bool:
        """Descarta a sugestão pendente."""

        if self._pending is None:
            return False

        self._pending = None
        return True
