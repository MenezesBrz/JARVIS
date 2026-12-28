
"""Histórico da sessão e recorte enviado ao modelo."""
from dataclasses import dataclass
import uuid


@dataclass(frozen=True)
class ContextReport:
    """Resumo do orçamento de contexto usado na última montagem."""

    messages_included: int
    messages_dropped: int
    chars_used: int
    max_chars: int | None
    truncated: bool


class Conversation:
    def __init__(self, limit: int = 40):
        self.session_id = uuid.uuid4().hex
        self._limit = limit
        self._messages: list[dict[str, str]] = []
        self.last_context_report: ContextReport | None = None

    def restore(
        self,
        session_id: str,
        messages: list[dict[str, str]],
    ) -> None:
        """Restaura uma conversa anteriormente salva."""
        message_limit = max(self._limit // 2, 1) * 2

        # Só entram pares completos (pergunta seguida da resposta), mesmo que
        # o recorte do banco comece no meio de uma troca.
        pairs: list[dict[str, str]] = []
        question = None
        for message in messages:
            if message["role"] == "user":
                question = message
            elif question is not None:
                pairs += [dict(question), dict(message)]
                question = None

        self.session_id = session_id
        self._messages = pairs[-message_limit:]
        self.last_context_report = None

    def context_with(
        self, user_text: str, max_chars: int | None = None
    ) -> list[dict[str, str]]:
        """Últimas trocas completas mais a nova mensagem, sem alterar o histórico."""
        pairs = max(self._limit // 2, 1)
        history = self._messages[-pairs * 2:]
        initial_count = len(history)
        size = len(user_text) + sum(len(m["content"]) for m in history)

        # Descarta as trocas mais antigas quando o texto não cabe no contexto.
        if max_chars is not None:
            # A última troca sempre fica: sem ela, "continue" perderia o sentido.
            while len(history) > 2 and size > max_chars:
                size -= len(history[0]["content"]) + len(history[1]["content"])
                history = history[2:]

        dropped = initial_count - len(history)
        self.last_context_report = ContextReport(
            messages_included=len(history) + 1,
            messages_dropped=dropped,
            chars_used=size,
            max_chars=max_chars,
            truncated=dropped > 0,
        )
        return history + [{"role": "user", "content": user_text}]

    def add_exchange(self, user_text: str, reply: str) -> None:
        """Adiciona uma troca bem-sucedida ao contexto."""
        self._messages.append({"role": "user", "content": user_text})
        self._messages.append({"role": "assistant", "content": reply})
        # Evita crescimento ilimitado em sessões muito longas.
        message_limit = max(self._limit // 2, 1) * 2
        if len(self._messages) > message_limit:
            self._messages = self._messages[-message_limit:]

    def clear(self, session_id: str | None = None) -> None:
        """Inicia uma nova sessão sem apagar o histórico salvo."""
        self._messages.clear()
        self.session_id = session_id or uuid.uuid4().hex
        self.last_context_report = None

    def __len__(self) -> int:
        return len(self._messages)
