"""Contrato abstrato para provedores de busca web."""
from abc import ABC, abstractmethod

from web_intelligence.models import SearchResponse


class SearchProvider(ABC):
    """Interface independente de provedor para busca web."""

    name: str

    @property
    @abstractmethod
    def online(self) -> bool:
        """Indica se o provedor tenta acessar um serviço externo."""

    @abstractmethod
    def search(
        self,
        query: str,
        *,
        language: str = "pt-BR",
        freshness: str = "any",
        max_results: int = 5,
    ) -> SearchResponse:
        """Executa a busca e retorna um SearchResponse normalizado."""

    @abstractmethod
    def health_check(self) -> dict[str, object]:
        """Retorna estado atual do provedor sem lançar exceções."""
