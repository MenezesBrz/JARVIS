"""Adaptador HTTP JSON para SearXNG (self-hosted), usando stdlib pura.

Referência da API: https://docs.searxng.org/dev/search_api.html
"""
from collections.abc import Callable
from http.client import HTTPException
import json
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import ProxyHandler, Request, build_opener

from web_intelligence.models import (
    SearchResponse,
    SearchResult,
    VALID_FRESHNESS,
    extract_domain,
    utc_now_iso,
)
from web_intelligence.search.base import SearchProvider

_MAX_RESPONSE_BYTES = 2 * 1024 * 1024  # 2 MB
_MAX_MAX_RESULTS = 25
_FRESHNESS_TO_SEARXNG = {
    "day": "day",
    "week": "week",
    "month": "month",
    "year": "year",
}

HttpFetcher = Callable[[str, float, dict[str, str]], tuple[int, bytes]]


def _default_http_get(url: str, timeout: float, headers: dict[str, str]) -> tuple[int, bytes]:
    opener = build_opener(ProxyHandler({}))
    req = Request(url, headers=headers, method="GET")
    with opener.open(req, timeout=timeout) as resp:
        status = int(getattr(resp, "status", 200))
        body = resp.read(_MAX_RESPONSE_BYTES + 1)
        if len(body) > _MAX_RESPONSE_BYTES:
            raise ValueError("Resposta do SearXNG excedeu o limite de 2 MB.")
        return status, body


def _validate_searxng_base_url(base_url: str) -> str:
    cleaned = base_url.strip().rstrip("/")
    if not cleaned:
        raise ValueError("URL do SearXNG não pode ser vazia.")
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("URL do SearXNG deve usar http:// ou https:// com host válido.")
    if parsed.username or parsed.password:
        raise ValueError("URL do SearXNG não deve conter credenciais embutidas.")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("URL do SearXNG contém porta inválida.") from exc
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("Porta do SearXNG fora do intervalo 1-65535.")
    if cleaned.endswith("/search"):
        cleaned = cleaned[: -len("/search")]
    return cleaned


def _safe_result_url(raw_url: object) -> str:
    if not isinstance(raw_url, str):
        return ""
    url = raw_url.strip()
    if not url:
        return ""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return ""
    if parsed.username or parsed.password:
        return ""
    return url


def _parse_unresponsive_engines(raw: object) -> tuple[str, ...]:
    if not isinstance(raw, list):
        return ()
    names: list[str] = []
    for item in raw:
        if isinstance(item, list) and item:
            engine = str(item[0]).strip()
            reason = str(item[1]).strip() if len(item) > 1 else ""
            names.append(f"{engine}: {reason}" if reason else engine)
        elif isinstance(item, str) and item.strip():
            names.append(item.strip())
    return tuple(names)


class SearXNGProvider(SearchProvider):
    """Cliente leve para uma instância SearXNG com saída JSON habilitada."""

    name = "searxng"

    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 8.0,
        engines: str = "",
        safesearch: int = 1,
        fetcher: HttpFetcher | None = None,
    ) -> None:
        self._base_url = _validate_searxng_base_url(base_url)
        if timeout <= 0:
            raise ValueError("timeout deve ser maior que zero.")
        self._timeout = float(timeout)
        self._engines = ",".join(
            part.strip() for part in engines.split(",") if part.strip()
        )
        self._safesearch = max(0, min(2, int(safesearch)))
        self._fetcher = fetcher or _default_http_get

    @property
    def online(self) -> bool:
        return True

    @property
    def base_url(self) -> str:
        return self._base_url

    def _build_search_url(
        self,
        query: str,
        *,
        language: str,
        freshness: str,
    ) -> str:
        params: dict[str, str] = {
            "q": query,
            "format": "json",
            "safesearch": str(self._safesearch),
        }
        if language:
            params["language"] = language
        time_range = _FRESHNESS_TO_SEARXNG.get(freshness)
        if time_range:
            params["time_range"] = time_range
        if self._engines:
            params["engines"] = self._engines
        return f"{self._base_url}/search?{urlencode(params)}"

    def search(
        self,
        query: str,
        *,
        language: str = "pt-BR",
        freshness: str = "any",
        max_results: int = 5,
    ) -> SearchResponse:
        clean_query = query.strip()
        norm_lang = (language or "pt-BR").strip()
        norm_freshness = freshness.strip().lower() if isinstance(freshness, str) else "any"
        if norm_freshness not in VALID_FRESHNESS:
            norm_freshness = "any"
        limit = max(1, min(_MAX_MAX_RESULTS, int(max_results)))

        if not clean_query:
            return SearchResponse(
                query="",
                provider=self.name,
                status="empty",
                results=(),
                language=norm_lang,
                freshness=norm_freshness,
                latency_s=0.0,
                error="Consulta vazia.",
            )

        url = self._build_search_url(
            clean_query,
            language=norm_lang,
            freshness=norm_freshness,
        )
        headers = {
            "Accept": "application/json",
            "User-Agent": "JARVIS-ARIA/3.0 (Local-First Assistant)",
        }
        t0 = time.monotonic()
        try:
            status_code, raw_bytes = self._fetcher(url, self._timeout, headers)
        except HTTPError as exc:
            return self._error_response(
                clean_query,
                norm_lang,
                norm_freshness,
                time.monotonic() - t0,
                f"SearXNG retornou HTTP {exc.code}.",
            )
        except (TimeoutError, URLError, OSError, HTTPException, ValueError) as exc:
            reason = str(exc).strip() or type(exc).__name__
            return self._error_response(
                clean_query,
                norm_lang,
                norm_freshness,
                time.monotonic() - t0,
                f"SearXNG indisponível: {reason[:160]}",
            )

        elapsed = round(time.monotonic() - t0, 3)
        if status_code != 200:
            return self._error_response(
                clean_query,
                norm_lang,
                norm_freshness,
                elapsed,
                f"SearXNG retornou status HTTP inesperado: {status_code}.",
            )

        try:
            payload = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return self._error_response(
                clean_query,
                norm_lang,
                norm_freshness,
                elapsed,
                "SearXNG retornou resposta JSON inválida.",
            )

        if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
            return self._error_response(
                clean_query,
                norm_lang,
                norm_freshness,
                elapsed,
                "Formato inesperado na resposta JSON do SearXNG.",
            )

        retrieved_at = utc_now_iso()
        seen_urls: set[str] = set()
        results: list[SearchResult] = []
        for item in payload["results"]:
            if not isinstance(item, dict):
                continue
            safe_url = _safe_result_url(item.get("url"))
            if not safe_url or safe_url in seen_urls:
                continue
            seen_urls.add(safe_url)
            title = str(item.get("title") or "").strip() or extract_domain(safe_url)
            snippet = str(item.get("content") or item.get("snippet") or "").strip()
            pub_raw = item.get("publishedDate") or item.get("published_at")
            published_at = str(pub_raw).strip() if pub_raw else None
            engines = item.get("engines")
            metadata: dict[str, object] = {}
            if item.get("engine"):
                metadata["engine"] = str(item["engine"])
            if isinstance(engines, list):
                metadata["engines"] = [str(e) for e in engines]
            if item.get("score") is not None:
                metadata["score"] = item["score"]
            if item.get("category"):
                metadata["category"] = str(item["category"])

            results.append(
                SearchResult(
                    title=title,
                    url=safe_url,
                    domain=extract_domain(safe_url),
                    snippet=snippet,
                    provider=self.name,
                    retrieved_at=retrieved_at,
                    published_at=published_at,
                    metadata=metadata,
                )
            )
            if len(results) >= limit:
                break

        unresponsive = _parse_unresponsive_engines(payload.get("unresponsive_engines"))
        return SearchResponse(
            query=clean_query,
            provider=self.name,
            status="ok" if results else "empty",
            results=tuple(results),
            language=norm_lang,
            freshness=norm_freshness,
            latency_s=elapsed,
            unresponsive_engines=unresponsive,
            retrieved_at=retrieved_at,
        )

    def _error_response(
        self,
        query: str,
        language: str,
        freshness: str,
        elapsed: float,
        message: str,
    ) -> SearchResponse:
        return SearchResponse(
            query=query,
            provider=self.name,
            status="error",
            results=(),
            language=language,
            freshness=freshness,
            latency_s=round(elapsed, 3),
            error=message,
        )

    def health_check(self) -> dict[str, object]:
        probe = self.search("test", max_results=1)
        return {
            "provider": self.name,
            "base_url": self._base_url,
            "online": True,
            "available": probe.ok,
            "latency_s": probe.latency_s,
            "unresponsive_engines": list(probe.unresponsive_engines),
            "error": probe.error,
        }
