"""Histórico da sessão e recorte enviado ao modelo."""
import uuid


class Conversation:
    def __init__(self, limit: int = 40):
        self.session_id = uuid.uuid4().hex
        self._limit = limit
        self._messages: list[dict[str, str]] = []

    def context_with(self, user_text: str) -> list[dict[str, str]]:
        """Últimas trocas completas mais a nova mensagem, sem alterar o histórico."""
        pairs = max(self._limit // 2, 1)
        return self._messages[-pairs * 2:] + [{"role": "user", "content": user_text}]

    def add_exchange(self, user_text: str, reply: str) -> None:
        # Só gravamos trocas bem-sucedidas: um erro de rede não corrompe o contexto.
        self._messages.append({"role": "user", "content": user_text})
        self._messages.append({"role": "assistant", "content": reply})

    def clear(self) -> None:
        self._messages.clear()
        self.session_id = uuid.uuid4().hex

    def __len__(self) -> int:
        return len(self._messages)
