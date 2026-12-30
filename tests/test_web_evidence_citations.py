"""Testes determinísticos das Fases 4, 5, 6 e 7 (Evidence, Citations, Cache, Orchestrator)."""
import threading
import time

import pytest

from core.knowledge import KnowledgeEngine
from web_intelligence.cache import ResearchCache
from web_intelligence.citations import ensure_sources_footer, validate_citations
from web_intelligence.models import SearchResponse, SearchResult
from web_intelligence.orchestrator import ResearchOrchestrator, classify_route
from web_intelligence.ranking import SourceEvaluator
from web_intelligence.search import OfflineSearchProvider, SearchProvider
from web_intelligence.security import FetchResponse
from web_intelligence.verification import EvidenceItem, build_evidence_package


class _FakeSearchProvider(SearchProvider):
    name = "fake_searxng"

    def __init__(self, results: list[SearchResult]):
        self._results = results
        self.calls = 0

    @property
    def online(self) -> bool:
        return True

    def search(self, query, *, language="pt-BR", freshness="any", max_results=5):
        self.calls += 1
        return SearchResponse(
            query=query,
            provider=self.name,
            status="ok" if self._results else "empty",
            results=tuple(self._results[:max_results]),
            language=language,
            freshness=freshness,
        )

    def health_check(self):
        return {"provider": self.name, "online": True, "available": True}


def test_source_evaluator_prioritizes_primary_and_fresh_sources():
    results = [
        SearchResult("Blog antigo sobre Python 3.13", "https://randomblog.example/py", "randomblog.example", "python 3.13 guia", "fake", published_at="2019-01-01"),
        SearchResult("Documentação oficial Python 3.13", "https://docs.python.org/3.13/", "docs.python.org", "python 3.13 novidades oficiais", "fake", published_at="2026-01-10"),
    ]
    ranked = SourceEvaluator().rank("python 3.13 novidades", results)
    assert ranked[0].result.domain == "docs.python.org"
    assert ranked[0].is_primary is True
    assert ranked[0].source_category == "official_docs"


def test_evidence_package_corroboration_and_conflict_detection():
    items = [
        EvidenceItem(1, "Doc A", "https://a.example", "a.example", "O pino trabalha em 3.3V.", "web"),
        EvidenceItem(2, "Doc B", "https://b.example", "b.example", "Ligue o sinal em 5V direto.", "web"),
    ]
    pkg = build_evidence_package("tensão gpio", items)
    assert pkg.corroborated is True
    assert len(pkg.conflicts) == 1
    assert pkg.conflicts[0].topic == "voltage"

    single = build_evidence_package("tensão gpio", [items[0]])
    assert single.corroborated is False
    assert single.warnings


def test_citation_validator_detects_valid_missing_and_broken_refs():
    sources = [
        EvidenceItem(1, "Docs Python", "https://docs.python.org/3.13/", "docs.python.org", "Python 3.13", "web"),
        EvidenceItem(2, "PEP 703", "https://peps.python.org/pep-0703/", "peps.python.org", "No GIL", "web"),
    ]
    rep_ok = validate_citations("Python 3.13 traz melhorias [1] e GIL opcional [2].", sources)
    assert rep_ok.status == "valid"
    assert rep_ok.citation_precision == 1.0
    assert rep_ok.citation_coverage == 1.0
    assert rep_ok.broken_ids == ()

    rep_broken = validate_citations("Segundo [1] e [9].", sources)
    assert rep_broken.status == "partial"
    assert rep_broken.citation_precision == 0.5
    assert rep_broken.broken_ids == (9,)

    rep_missing = validate_citations("Sem nenhuma referência.", sources)
    assert rep_missing.status == "missing"

    with_footer, _ = ensure_sources_footer("Resposta curta [1].", sources)
    assert "Fontes:" in with_footer
    assert "[1] Docs Python — https://docs.python.org/3.13/" in with_footer


def test_research_cache_ttl_and_stats():
    cache = ResearchCache(":memory:", default_ttl_s=1.0)
    assert cache.get("k1") is None
    cache.set("k1", {"ok": True}, ttl_s=10.0)
    assert cache.get("k1") == {"ok": True}
    cache.set("k_exp", {"old": True}, ttl_s=0.05)
    time.sleep(0.08)
    assert cache.get("k_exp") is None
    st = cache.stats()
    assert st["hits"] == 1
    assert st["misses"] == 2
    cache.close()


def test_knowledge_engine_requires_approval_for_web_ingestion():
    kb = KnowledgeEngine(":memory:")
    with pytest.raises(PermissionError):
        kb.ingest_web_document(url="https://example.org/doc", title="Doc", markdown="Texto valido longo o suficiente.", approved_by_user=False)
    res = kb.ingest_web_document(
        url="https://example.org/doc",
        title="Doc Web Aprovado",
        markdown="# Guia\nInformação técnica verificada sobre sensor BMP280 I2C 3.3V.",
        approved_by_user=True,
    )
    assert res == "added"
    assert kb.ingest_web_document(
        url="https://example.org/doc",
        title="Doc Web Aprovado",
        markdown="# Guia\nInformação técnica verificada sobre sensor BMP280 I2C 3.3V.",
        approved_by_user=True,
    ) == "unchanged"
    hits = kb.search_hits("BMP280 I2C")
    assert hits and hits[0].category == "web_approved"
    kb.close()


def test_orchestrator_uses_cache_extracts_and_supports_cancel():
    fake = _FakeSearchProvider([
        SearchResult("Docs Python", "https://docs.python.org/3.13/", "docs.python.org", "python 3.13", "fake", published_at="2026-01-01"),
    ])

    def _page_fetcher(url: str, **kwargs):
        if url.endswith("/robots.txt"):
            return FetchResponse(url, url, 404, {"content-type": "text/plain"}, b"")
        return FetchResponse(url, url, 200, {"content-type": "text/html"}, b"<html><title>Python 3.13</title><p>Novidades oficiais Python 3.13.</p></html>")

    orch = ResearchOrchestrator(fake, page_fetcher=_page_fetcher, max_pages=1)
    r1 = orch.research("versao atual python 3.13")
    assert r1.status == "ok"
    assert r1.extracted_count == 1
    assert r1.cache_hit is False
    assert fake.calls == 1

    r2 = orch.research("versao atual python 3.13")
    assert r2.status == "ok"
    assert r2.cache_hit is True
    assert fake.calls == 1  # servido do cache

    cancel = threading.Event()
    cancel.set()
    r_cancel = orch.research("teste", cancel_event=cancel)
    assert r_cancel.status == "cancelled"

    off = ResearchOrchestrator(OfflineSearchProvider())
    assert off.research("python").status == "offline"


def test_classify_route_modes():
    assert classify_route("quanto é 12 * 8?", web_enabled=True) == "deterministic"
    assert classify_route("qual a arquitetura do JARVIS?", web_enabled=True) == "local_rag"
    assert classify_route("qual a versao atual do Python 2026?", web_enabled=True) == "live_web"
    assert classify_route("qual a versao atual do Python 2026?", web_enabled=False) == "local_rag"
    assert classify_route("comparar firmware esp32 com cve-2026 recente", web_enabled=True) == "hybrid"
