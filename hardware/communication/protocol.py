"""Enquadramento (JSON Lines) e detecção de duplicatas, sem saber o transporte."""
from collections import deque

from hardware.communication.message import MAX_MESSAGE_BYTES


class LineBuffer:
    """Junta pedaços recebidos até formar linhas completas."""

    def __init__(self, limit: int = MAX_MESSAGE_BYTES):
        self._limit = limit
        self._buffer = bytearray()
        self._discarding = False
        self.discarded = 0

    def feed(self, chunk: bytes) -> list[bytes]:
        lines = []
        *complete, rest = (chunk or b"").split(b"\n")
        for part in complete:
            self._append(part)
            if not self._discarding and self._buffer.strip():
                lines.append(bytes(self._buffer))
            self._buffer.clear()
            self._discarding = False
        self._append(rest)
        return lines

    def _append(self, part: bytes) -> None:
        if self._discarding:
            return
        if len(self._buffer) + len(part) >= self._limit:
            # Linha longa demais: ignora tudo até a próxima quebra.
            self._buffer.clear()
            self._discarding = True
            self.discarded += 1
            return
        self._buffer += part


class DuplicateFilter:
    """Lembra os últimos identificadores recebidos."""

    def __init__(self, size: int = 256):
        self._order: deque[str] = deque(maxlen=size)

    def seen(self, message_id: str) -> bool:
        if message_id in self._order:
            return True
        self._order.append(message_id)
        return False

    def clear(self) -> None:
        self._order.clear()
