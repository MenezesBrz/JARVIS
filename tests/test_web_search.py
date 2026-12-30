"""Testes determinísticos da Fase 2 (Web Search Foundation) com HTTP simulado."""
import json
from urllib.error import HTTPError, URLError

import pytest

from config import ConfigError, Settings, load_settings
from web_intelligence import (
    OfflineSearchProvider,
    SearXNGProvider,
    create_search_provider,
)


def _mock_fetcher(payload: dict, status: int = 200, captured: dict | None = None):
    raw = json.dumps(payload).encode("utf-8")

    def _fetch(url: str, timeout: float, headers: dict[str, str]):
        if captured is not None:
            captured["url"] = url
            captured["timeout"] = timeout
            captured["headers"] = headers
        return status, raw

    return _fetch


def test_offline_provider_never_uses_network():
    provider = OfflineSearchProvider()
    assert provider.online is False
    resp = provider.search("Python 3.13", language="pt-BR", freshness="invalid", max_results=3)
    assert resp.status == "offline"
    assert resp.ok is False
    assert resp.results == ()
    assert resp.freshness == "any"
    health = provider.health_check()
    assert health["online"] is False
    assert health["available"] is False


def test_default_settings_keep_web_disabled_and_offline(monkeypatch):
    for key in (
        "JARVIS_WEB_ENABLED",
        "JARVIS_WEB_PROVIDER",
        "JARVIS_SEARXNG_URL",
        "JARVIS_SEARXNG_ENGINES",
    ):
        monkeypatch.delenv(key, raising=False)
    settings = load_settings()
    assert settings.web_enabled is False
    assert settings.web_provider == "offline"
    provider = create_search_provider(settings)
    assert isinstance(provider, OfflineSearchProvider)


def test_config_requires_searxng_url_when_enabled(monkeypatch):
    monkeypatch.setenv("JARVIS_WEB_ENABLED", "true")
    monkeypatch.setenv("JARVIS_WEB_PROVIDER", "searxng")
    monkeypatch.delenv("JARVIS_SEARXNG_URL", raising=False)
    with pytest.raises(ConfigError):
        load_settings()


def test_config_rejects_credentials_in_searxng_url(monkeypatch):
    monkeypatch.setenv("JARVIS_WEB_ENABLED", "true")
    monkeypatch.setenv("JARVIS_WEB_PROVIDER", "searxng")
    monkeypatch.setenv("JARVIS_SEARXNG_URL", "http://user:pass@127.0.0.1:8080")
    with pytest.raises(ConfigError):
        load_settings()


def test_factory_creates_searxng_provider_when_configured():
    settings = Settings(
        web_enabled=True,
        web_provider="searxng",
        searxng_url="http://127.0.0.1:8080",
        searxng_engines="duckduckgo, wikipedia",
        web_timeout=5.0,
    )
    provider = create_search_provider(settings)
    assert isinstance(provider, SearXNGProvider)
    assert provider.online is True
    assert provider.base_url == "http://127.0.0.1:8080"


def test_searxng_normalizes_results_deduplicates_and_filters_unsafe_urls():
    captured: dict = {}
    payload = {
        "results": [
            {
                "title": "Python Docs",
                "url": "https://www.python.org/doc/",
                "content": "Official Python documentation.",
                "publishedDate": "2026-01-10T12:00:00Z",
                "engine": "duckduckgo",
                "engines": ["duckduckgo", "brave"],
                "score": 4.2,
                "category": "general",
            },
            {
                "title": "Duplicate Python Docs",
                "url": "https://www.python.org/doc/",
                "content": "Should be ignored.",
            },
            {
                "title": "Unsafe Scheme",
                "url": "javascript:alert(1)",
                "content": "Must be filtered.",
            },
            {
                "title": "Creds URL",
                "url": "https://user:secret@example.com/private",
                "content": "Must be filtered.",
            },
            {
                "title": "ESP32 Docs",
                "url": "https://docs.espressif.com/projects/esp-idf/",
                "content": "ESP-IDF reference.",
            },
        ],
        "unresponsive_engines": [["qwant", "timeout"]],
    }
    provider = SearXNGProvider(
        "http://127.0.0.1:8080/search",
        timeout=6.0,
        engines="duckduckgo, brave",
        fetcher=_mock_fetcher(payload, captured=captured),
    )
    resp = provider.search("python esp32", language="pt-BR", freshness="month", max_results=5)
    assert resp.status == "ok"
    assert resp.ok is True
    assert len(resp.results) == 2
    assert resp.results[0].domain == "python.org"
    assert resp.results[0].published_at == "2026-01-10T12:00:00Z"
    assert resp.results[0].metadata["engines"] == ["duckduckgo", "brave"]
    assert resp.unresponsive_engines == ("qwant: timeout",)
    assert "format=json" in captured["url"]
    assert "language=pt-BR" in captured["url"]
    assert "time_range=month" in captured["url"]
    assert "engines=duckduckgo%2Cbrave" in captured["url"]
    assert captured["timeout"] == 6.0


def test_searxng_handles_empty_query_and_empty_results():
    provider = SearXNGProvider(
        "http://127.0.0.1:8080",
        fetcher=_mock_fetcher({"results": []}),
    )
    r_empty_q = provider.search("   ")
    assert r_empty_q.status == "empty"
    assert r_empty_q.results == ()

    r_empty_res = provider.search("termo inexistente")
    assert r_empty_res.status == "empty"
    assert r_empty_res.ok is True


def test_searxng_graceful_failures():
    def _http_err(url, timeout, headers):
        raise HTTPError(url, 503, "Service Unavailable", {}, None)

    def _timeout(url, timeout, headers):
        raise TimeoutError("timed out")

    def _url_err(url, timeout, headers):
        raise URLError("connection refused")

    for fetcher, expected in [
        (_http_err, "HTTP 503"),
        (_timeout, "indisponível"),
        (_url_err, "indisponível"),
        (lambda u, t, h: (200, b"{not json"), "JSON inválida"),
        (lambda u, t, h: (200, b'{"no_results": 1}'), "Formato inesperado"),
    ]:
        p = SearXNGProvider("http://127.0.0.1:8080", fetcher=fetcher)
        resp = p.search("teste")
        assert resp.status == "error"
        assert resp.ok is False
        assert expected in resp.error
        assert p.health_check()["available"] is False


def test_searxng_rejects_invalid_base_url():
    for bad in ("", "ftp://127.0.0.1:8080", "http://user:pw@127.0.0.1:8080", "http://127.0.0.1:99999"):
        with pytest.raises(ValueError):
            SearXNGProvider(bad)
