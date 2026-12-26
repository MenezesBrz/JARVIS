
"""Histórico da sessão e recorte enviado ao modelo."""
import uuid


class Conversation:
    def __init__(self, limit: int = 40):
        self.session_id = uuid.uuid4().hex
        self._limit = limit
        self._messages: list[dict[str, str]] = []

    def restore(
        self,
        session_id: str,
        messages: list[dict[str, str]],
    ) -> None:
        """Restaura uma conversa anteriormente salva."""
        message_limit = max(self._limit // 2, 1) * 2

        self.session_id = session_id
        self._messages = [
            dict(message)
            for message in messages[-message_limit:]
        ]

    def context_with(self, user_text: str) -> list[dict[str, str]]:
        """Últimas trocas completas mais a nova mensagem, sem alterar o histórico."""
        pairs = max(self._limit // 2, 1)
        return self._messages[-pairs * 2:] + [
            {"role": "user", "content": user_text}
        ]

    def add_exchange(self, user_text: str, reply: str) -> None:
        """Adiciona uma troca bem-sucedida ao contexto."""
        self._messages.append({"role": "user", "content": user_text})
        self._messages.append({"role": "assistant", "content": reply})

    def clear(self) -> None:
        """Inicia uma nova sessão sem apagar o histórico salvo."""
        self._messages.clear()
        self.session_id = uuid.uuid4().hex

    def __len__(self) -> int:
        return len(self._messages)
