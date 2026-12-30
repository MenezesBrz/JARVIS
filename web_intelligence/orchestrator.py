"""Orquestrador de pesquisa híbrida (local + web) com orçamento, cache e histórico."""
from collections import deque
from dataclasses import dataclass, field
import re
import threading
import time

from web_intelligence.cache import ResearchCache
from web_intelligence.extraction import PageFetcher, RobotsChecker, fetch_and_extract
from web_intelligence.models import SearchResult, utc_now_iso
from web_intelligence.ranking import RankedSource, SourceEvaluator
from web_intelligence.search import OfflineSearchProvider, SearchProvider
from web_intelligence.verification import EvidenceItem, EvidencePackage, build_evidence_package

_LOCAL_PROJECT_HINTS = (
    "jarvis", "esp32", "ld2410", "tp4056", "tca9548a", "dfplayer",
    "mpu6050", "comando /", "/status", "/modelos", "/conhecimento",
    "arquitetura", "firmware", "pinout", "protocolo v1", "sqlite",
)
_CURRENT_WEB_HINTS = (
    "versao atual", "versão atual", "latest", "ultimas noticias", "últimas notícias",
    "hoje", "agora", "2026", "2025", "cve-", "vulnerabilidade recente",
    "lancamento", "lançamento", "preco", "preço", "cotacao", "cotação",
    "atualizacao", "atualização", "release notes", "changelog oficial",
)
_DETERMINISTIC_RE = re.compile(r"^\s*(?:quanto\s+[eé]\s+)?[\d\s+\-*/().,^%]+\??\s*$", re.IGNORECASE)


def classify_route(query: str, *, web_enabled: bool = False) -> str:
    """Roteamento determinístico transparente entre local, RAG, web e híbrido."""
    q = (query or "").strip().lower()
    if not q:
        return "insufficient"
    if _DETERMINISTIC_RE.match(q) and any(op in q for op in "+-*/^%"):
        return "deterministic"
    wants_local = any(h in q for h in _LOCAL_PROJECT_HINTS)
    wants_web = any(h in q for h in _CURRENT_WEB_HINTS)
    if wants_local and wants_web:
        return "hybrid" if web_enabled else "local_rag"
    if wants_web:
        return "live_web" if web_enabled else "local_rag"
    if wants_local:
        return "local_rag"
    return "local_rag"


@dataclass(frozen=True)
class ResearchReport:
    query: str
    route: str
    status: str  # "ok" | "offline" | "empty" | "cancelled" | "error"
    provider: str
    search_results: tuple[SearchResult, ...] = ()
    ranked_sources: tuple[RankedSource, ...] = ()
    extracted_count: int = 0
    evidence: EvidencePackage | None = None
    cache_hit: bool = False
    latency_s: float = 0.0
    error: str = ""
    timestamp: str = field(default_factory=utc_now_iso)


class ResearchOrchestrator:
    """Coordena busca, cache, ranking, extração segura e pacote de evidências."""

    def __init__(
        self,
        provider: SearchProvider | None = None,
        *,
        cache: ResearchCache | None = None,
        evaluator: SourceEvaluator | None = None,
        robots_checker: RobotsChecker | None = None,
        page_fetcher: PageFetcher | None = None,
        max_search_results: int = 5,
        max_pages: int = 2,
        timeout_s: float = 8.0,
    ) -> None:
        self._provider = provider or OfflineSearchProvider()
        self._cache = cache or ResearchCache(":memory:")
        self._evaluator = evaluator or SourceEvaluator()
        self._robots = robots_checker or RobotsChecker()
        self._page_fetcher = page_fetcher
        self._max_search_results = max(1, min(10, int(max_search_results)))
        self._max_pages = max(0, min(5, int(max_pages)))
        self._timeout_s = float(timeout_s)
        self._lock = threading.Lock()
        self._history: deque[ResearchReport] = deque(maxlen=50)
        self._last_report: ResearchReport | None = None

    @property
    def provider(self) -> SearchProvider:
        return self._provider

    @property
    def web_enabled(self) -> bool:
        return bool(self._provider.online)

    def history(self) -> list[ResearchReport]:
        with self._lock:
            return list(self._history)

    def status(self) -> dict[str, object]:
        with self._lock:
            last = self._last_report
        return {
            "enabled": self.web_enabled,
            "provider": self._provider.name,
            "online": self._provider.online,
            "cache": self._cache.stats(),
            "history_count": len(self._history),
            "last_query": last.query if last else "",
            "last_status": last.status if last else "idle",
            "last_extracted": last.extracted_count if last else 0,
            "last_latency_s": last.latency_s if last else 0.0,
        }

    def research(
        self,
        query: str,
        *,
        language: str = "pt-BR",
        freshness: str = "any",
        extract_pages: bool = True,
        cancel_event: threading.Event | None = None,
    ) -> ResearchReport:
        t0 = time.monotonic()
        clean_q = (query or "").strip()
        route = classify_route(clean_q, web_enabled=self.web_enabled)
        if not clean_q:
            report = ResearchReport(query="", route="insufficient", status="empty", provider=self._provider.name)
            self._record(report)
            return report
        if cancel_event is not None and cancel_event.is_set():
            report = ResearchReport(query=clean_q, route=route, status="cancelled", provider=self._provider.name, error="Pesquisa cancelada.")
            self._record(report)
            return report
        if not self._provider.online:
            report = ResearchReport(
                query=clean_q,
                route=route,
                status="offline",
                provider=self._provider.name,
                error="Busca web desativada ou offline.",
            )
            self._record(report)
            return report

        cache_key = f"search:{self._provider.name}:{language}:{freshness}:{clean_q.lower()}"
        cached = self._cache.get(cache_key)
        cache_hit = False
        if isinstance(cached, list):
            cache_hit = True
            results = [SearchResult(**item) for item in cached]
        else:
            resp = self._provider.search(
                clean_q,
                language=language,
                freshness=freshness,
                max_results=self._max_search_results,
            )
            if resp.status == "error":
                report = ResearchReport(
                    query=clean_q,
                    route=route,
                    status="error",
                    provider=self._provider.name,
                    latency_s=round(time.monotonic() - t0, 3),
                    error=resp.error,
                )
                self._record(report)
                return report
            results = list(resp.results)
            if results:
                self._cache.set(
                    cache_key,
                    [
                        {
                            "title": r.title,
                            "url": r.url,
                            "domain": r.domain,
                            "snippet": r.snippet,
                            "provider": r.provider,
                            "retrieved_at": r.retrieved_at,
                            "published_at": r.published_at,
                            "metadata": r.metadata,
                        }
                        for r in results
                    ],
                )

        if not results:
            report = ResearchReport(
                query=clean_q,
                route=route,
                status="empty",
                provider=self._provider.name,
                cache_hit=cache_hit,
                latency_s=round(time.monotonic() - t0, 3),
            )
            self._record(report)
            return report

        ranked = self._evaluator.rank(clean_q, results)
        evidence_items: list[EvidenceItem] = []
        extracted = 0
        for idx, rs in enumerate(ranked[: self._max_pages if extract_pages else len(ranked)], 1):
            if cancel_event is not None and cancel_event.is_set():
                break
            content = rs.result.snippet
            pub = rs.result.published_at
            chash = ""
            risk = "low"
            if extract_pages and self._max_pages > 0:
                kwargs = {
                    "timeout": self._timeout_s,
                    "respect_robots": True,
                    "robots_checker": self._robots,
                    "cancel_event": cancel_event,
                }
                if self._page_fetcher is not None:
                    kwargs["fetcher"] = self._page_fetcher
                ext = fetch_and_extract(rs.result.url, **kwargs)
                if ext.status == "ok" and ext.page is not None:
                    content = ext.page.markdown[:1200]
                    pub = ext.page.published_at or pub
                    chash = ext.page.content_hash
                    risk = ext.page.security_risk
                    extracted += 1
            evidence_items.append(
                EvidenceItem(
                    source_id=idx,
                    title=rs.result.title,
                    url=rs.result.url,
                    domain=rs.result.domain,
                    content=content,
                    source_type="web",
                    source_category=rs.source_category,
                    is_primary=rs.is_primary,
                    published_at=pub,
                    retrieved_at=rs.result.retrieved_at,
                    content_hash=chash,
                    risk_level=risk,
                )
            )

        package = build_evidence_package(clean_q, evidence_items)
        report = ResearchReport(
            query=clean_q,
            route=route,
            status="ok",
            provider=self._provider.name,
            search_results=tuple(results),
            ranked_sources=tuple(ranked),
            extracted_count=extracted,
            evidence=package,
            cache_hit=cache_hit,
            latency_s=round(time.monotonic() - t0, 3),
        )
        self._record(report)
        return report

    def _record(self, report: ResearchReport) -> None:
        with self._lock:
            self._last_report = report
            self._history.appendleft(report)
