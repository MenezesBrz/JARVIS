"""Interface comum aos meios físicos (USB serial e Wi-Fi)."""
from abc import ABC, abstractmethod


class TransportError(Exception):
    """Falha no meio físico: a conexão deve ser reaberta."""


class Transport(ABC):
    name: str = "transporte"
    requires_auth: bool = False

    @abstractmethod
    def open(self) -> None:
        """Abre a conexão ou lança TransportError."""

    @abstractmethod
    def read(self) -> bytes:
        """Devolve o que chegou; b"" se nada chegou em cerca de 0,1 s."""

    @abstractmethod
    def write(self, data: bytes) -> None:
        """Envia todos os bytes ou lança TransportError."""

    @abstractmethod
    def close(self) -> None:
        """Fecha; pode ser chamado mais de uma vez."""
