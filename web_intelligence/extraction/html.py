"""Extrator HTML → Markdown/texto em biblioteca padrão Python (sem HTTPX/Playwright)."""
from collections.abc import Callable
from dataclasses import dataclass, field
from html.parser import HTMLParser
import json
import re
import threading
import time
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

from web_intelligence.models import extract_domain, utc_now_iso
from web_intelligence.security.content import sanitize_untrusted_content
from web_intelligence.security.url import (
    FetchResponse,
    URLSecurityError,
    fetch_url_safely,
)

USER_AGENT = "JARVIS-ARIA/3.0"
_SKIP_TAGS = frozenset({
    "script", "style", "noscript", "svg", "iframe",
    "nav", "footer", "aside", "form", "button", "select", "textarea",
})
_BLOCK_TAGS = frozenset({
    "p", "div", "section", "article", "main", "blockquote", "li", "tr", "br",
})
_CHARSET_RE = re.compile(r"charset\s*=\s*['\"]?([a-zA-Z0-9._-]+)", re.IGNORECASE)
_META_DATE_KEYS = frozenset({
    "article:published_time", "article:modified_time", "og:updated_time",
    "date", "pubdate", "publish-date", "published_date", "dc.date",
    "dc.date.issued", "last-modified",
})
_MULTI_NEWLINES = re.compile(r"\n{3,}")
_MULTI_SPACES = re.compile(r"[ \t]{2,}")

PageFetcher = Callable[..., FetchResponse]


@dataclass(frozen=True)
class ExtractedPage:
    url: str
    canonical_url: str
    domain: str
    title: str
    markdown: str
    description: str = ""
    author: str = ""
    published_at: str | None = None
    modified_at: str | None = None
    retrieved_at: str = field(default_factory=utc_now_iso)
    content_hash: str = ""
    security_risk: str = "low"
    security_findings: tuple[str, ...] = ()
    truncated: bool = False


@dataclass(frozen=True)
class ExtractionResult:
    status: str  # "ok" | "blocked_robots" | "blocked_security" | "error"
    page: ExtractedPage | None = None
    error: str = ""
    latency_s: float = 0.0


def _decode_html(raw: bytes, content_type: str) -> str:
    match = _CHARSET_RE.search(content_type or "")
    candidates: list[str] = []
    if match:
        candidates.append(match.group(1).strip())
    head_sample = raw[:4096].decode("ascii", errors="ignore")
    meta_match = _CHARSET_RE.search(head_sample)
    if meta_match:
        candidates.append(meta_match.group(1).strip())
    candidates.extend(["utf-8", "latin-1"])

    for enc in candidates:
        try:
            return raw.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", errors="replace")


def _extract_json_ld_dates(raw_json: str) -> tuple[str | None, str | None, str]:
    try:
        data = json.loads(raw_json)
    except ValueError:
        return None, None, ""
    items = data if isinstance(data, list) else [data]
    pub = mod = None
    author = ""
    for obj in items:
        if not isinstance(obj, dict):
            continue
        if pub is None and obj.get("datePublished"):
            pub = str(obj["datePublished"]).strip()
        if mod is None and obj.get("dateModified"):
            mod = str(obj["dateModified"]).strip()
        auth = obj.get("author")
        if not author:
            if isinstance(auth, dict) and auth.get("name"):
                author = str(auth["name"]).strip()
            elif isinstance(auth, str):
                author = auth.strip()
    return pub, mod, author


class _MarkdownHTMLParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self._skip_depth = 0
        self._in_title = False
        self._in_pre = False
        self._in_json_ld = False
        self._in_header_bar = False
        self._header_bar_depth = 0
        self._in_table_row = False
        self._current_row: list[str] = []
        self._current_cell: list[str] = []
        self._in_cell = False
        self._heading_level = 0
        self._list_stack: list[str] = []
        self._json_ld_buf: list[str] = []

        self.title_parts: list[str] = []
        self.og_title = ""
        self.description = ""
        self.author = ""
        self.canonical_url = ""
        self.published_at: str | None = None
        self.modified_at: str | None = None
        self.out: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if t == "script":
            if attr_map.get("type", "").lower() == "application/ld+json":
                self._in_json_ld = True
                self._json_ld_buf.clear()
            else:
                self._skip_depth += 1
            return

        if t in _SKIP_TAGS:
            self._skip_depth += 1
            return

        if t == "header" and not self._in_header_bar:
            # Ignora apenas `<header>` de topo/navegação quando não contém H1;
            # simplificamos marcando skip para evitar menus repetitivos.
            self._in_header_bar = True
            self._header_bar_depth = 1
            return
        if self._in_header_bar:
            if t == "header":
                self._header_bar_depth += 1
            return

        if self._skip_depth > 0:
            return

        if t == "title":
            self._in_title = True
        elif t == "meta":
            key = (attr_map.get("property") or attr_map.get("name") or "").lower().strip()
            val = attr_map.get("content", "").strip()
            if not val:
                return
            if key == "og:title" and not self.og_title:
                self.og_title = val
            elif key in {"description", "og:description"} and not self.description:
                self.description = val
            elif key in {"author", "article:author"} and not self.author:
                self.author = val
            elif key in _META_DATE_KEYS:
                if "modified" in key or "updated" in key:
                    self.modified_at = self.modified_at or val
                else:
                    self.published_at = self.published_at or val
        elif t == "link":
            rel = attr_map.get("rel", "").lower()
            href = attr_map.get("href", "").strip()
            if "canonical" in rel.split() and href and not self.canonical_url:
                self.canonical_url = urljoin(self.base_url, href)
        elif t == "time":
            dt = attr_map.get("datetime", "").strip()
            if dt and not self.published_at:
                self.published_at = dt
        elif t in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._heading_level = int(t[1])
            self.out.append("\n\n" + "#" * self._heading_level + " ")
        elif t == "pre":
            self._in_pre = True
            self.out.append("\n\n```\n")
        elif t in {"ul", "ol"}:
            self._list_stack.append(t)
            self.out.append("\n")
        elif t == "li":
            bullet = "1. " if self._list_stack and self._list_stack[-1] == "ol" else "- "
            self.out.append("\n" + bullet)
        elif t == "tr":
            self._in_table_row = True
            self._current_row = []
        elif t in {"td", "th"} and self._in_table_row:
            self._in_cell = True
            self._current_cell = []
        elif t == "br":
            self.out.append("\n")
        elif t in _BLOCK_TAGS:
            self.out.append("\n\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "script" and self._in_json_ld:
            self._in_json_ld = False
            pub, mod, auth = _extract_json_ld_dates("".join(self._json_ld_buf))
            self.published_at = self.published_at or pub
            self.modified_at = self.modified_at or mod
            self.author = self.author or auth
            self._json_ld_buf.clear()
            return
        if t in _SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if self._in_header_bar:
            if t == "header":
                self._header_bar_depth -= 1
                if self._header_bar_depth <= 0:
                    self._in_header_bar = False
            return
        if self._skip_depth > 0:
            return

        if t == "title":
            self._in_title = False
        elif t in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._heading_level = 0
            self.out.append("\n\n")
        elif t == "pre":
            self._in_pre = False
            self.out.append("\n```\n\n")
        elif t in {"ul", "ol"} and self._list_stack:
            self._list_stack.pop()
            self.out.append("\n")
        elif t in {"td", "th"} and self._in_cell:
            cell_text = " ".join("".join(self._current_cell).split())
            self._current_row.append(cell_text)
            self._in_cell = False
            self._current_cell = []
        elif t == "tr" and self._in_table_row:
            if any(self._current_row):
                self.out.append("\n| " + " | ".join(self._current_row) + " |\n")
            self._in_table_row = False
            self._current_row = []
        elif t in _BLOCK_TAGS:
            self.out.append("\n")

    def handle_data(self, data: str) -> None:
        if self._in_json_ld:
            self._json_ld_buf.append(data)
            return
        if self._skip_depth > 0 or self._in_header_bar:
            return
        if self._in_title:
            self.title_parts.append(data)
            return
        if self._in_cell:
            self._current_cell.append(data)
            return
        if self._in_pre:
            self.out.append(data)
            return
        cleaned = _MULTI_SPACES.sub(" ", data.replace("\r", " ").replace("\n", " "))
        if cleaned:
            self.out.append(cleaned)

    def handle_comment(self, data: str) -> None:
        # Comentários HTML são sempre descartados (vetor comum de prompt injection).
        return


def extract_html(
    raw_bytes: bytes,
    *,
    url: str,
    content_type: str = "text/html; charset=utf-8",
    max_chars: int = 12000,
) -> ExtractedPage:
    """Converte bytes HTML em ExtractedPage com Markdown limpo e sanitizado."""
    import hashlib

    html_text = _decode_html(raw_bytes, content_type)
    parser = _MarkdownHTMLParser(url)
    parser.feed(html_text)
    parser.close()

    raw_md = "".join(parser.out)
    lines = [line.rstrip() for line in raw_md.splitlines()]
    normalized = _MULTI_NEWLINES.sub("\n\n", "\n".join(lines)).strip()

    sec = sanitize_untrusted_content(normalized)
    text = sec.sanitized_text
    truncated = len(text) > max_chars
    if truncated:
        text = text[: max_chars - 3].rstrip() + "..."

    raw_title = " ".join("".join(parser.title_parts).split()) or parser.og_title or extract_domain(url)
    safe_title = sanitize_untrusted_content(raw_title).sanitized_text[:200]
    canonical = parser.canonical_url or url
    content_hash = hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()

    return ExtractedPage(
        url=url,
        canonical_url=canonical,
        domain=extract_domain(canonical) or extract_domain(url),
        title=safe_title,
        markdown=text,
        description=sanitize_untrusted_content(parser.description).sanitized_text[:400],
        author=sanitize_untrusted_content(parser.author).sanitized_text[:120],
        published_at=parser.published_at,
        modified_at=parser.modified_at,
        content_hash=content_hash,
        security_risk=sec.risk_level,
        security_findings=sec.findings,
        truncated=truncated,
    )


class RobotsChecker:
    """Cache leve de `robots.txt` usando exclusivamente `fetch_url_safely`."""

    def __init__(self, *, user_agent: str = USER_AGENT, ttl_s: float = 3600.0) -> None:
        self._ua = user_agent
        self._ttl_s = ttl_s
        self._cache: dict[str, tuple[float, RobotFileParser | None]] = {}
        self._lock = threading.Lock()

    def is_allowed(
        self,
        url: str,
        *,
        fetcher: PageFetcher = fetch_url_safely,
        timeout: float = 5.0,
    ) -> bool:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return False
        origin = f"{parsed.scheme}://{parsed.netloc}"
        now = time.monotonic()
        with self._lock:
            cached = self._cache.get(origin)
            if cached is not None and (now - cached[0]) < self._ttl_s:
                rp = cached[1]
                return True if rp is None else rp.can_fetch(self._ua, url)

        robots_url = f"{origin}/robots.txt"
        rp: RobotFileParser | None = None
        try:
            resp = fetcher(robots_url, timeout=timeout, max_bytes=200_000, max_redirects=3)
            if resp.status == 200:
                parser = RobotFileParser()
                parser.parse(resp.body.decode("utf-8", errors="replace").splitlines())
                rp = parser
            elif resp.status in {401, 403}:
                # Acesso explicitamente restrito ao robots.txt -> conservadoramente bloqueia.
                parser = RobotFileParser()
                parser.parse(["User-agent: *", "Disallow: /"])
                rp = parser
            # 404/410 -> sem restrição (RFC 9309).
        except (URLSecurityError, OSError, TimeoutError):
            # Em caso de falha de segurança na URL de robots.txt, bloqueia.
            return False

        with self._lock:
            self._cache[origin] = (now, rp)
        return True if rp is None else rp.can_fetch(self._ua, url)


def fetch_and_extract(
    url: str,
    *,
    timeout: float = 8.0,
    max_bytes: int = 1_000_000,
    max_chars: int = 12000,
    respect_robots: bool = True,
    robots_checker: RobotsChecker | None = None,
    cancel_event: threading.Event | None = None,
    fetcher: PageFetcher = fetch_url_safely,
) -> ExtractionResult:
    """Baixa e extrai uma página web respeitando segurança de URL e robots.txt."""
    t0 = time.monotonic()
    if cancel_event is not None and cancel_event.is_set():
        return ExtractionResult(status="error", error="Extração cancelada.", latency_s=0.0)

    if respect_robots:
        checker = robots_checker or RobotsChecker()
        if not checker.is_allowed(url, fetcher=fetcher, timeout=min(timeout, 5.0)):
            return ExtractionResult(
                status="blocked_robots",
                error="Bloqueado por robots.txt ou política de acesso do host.",
                latency_s=round(time.monotonic() - t0, 3),
            )

    try:
        resp = fetcher(
            url,
            timeout=timeout,
            max_bytes=max_bytes,
            cancel_event=cancel_event,
        )
    except URLSecurityError as exc:
        return ExtractionResult(
            status="blocked_security",
            error=str(exc),
            latency_s=round(time.monotonic() - t0, 3),
        )
    except (OSError, TimeoutError) as exc:
        return ExtractionResult(
            status="error",
            error=f"Falha de rede: {str(exc)[:160] or type(exc).__name__}",
            latency_s=round(time.monotonic() - t0, 3),
        )

    elapsed = round(time.monotonic() - t0, 3)
    if resp.status != 200:
        return ExtractionResult(
            status="error",
            error=f"HTTP {resp.status} ao obter a página.",
            latency_s=elapsed,
        )

    ctype = resp.headers.get("content-type", "text/html")
    low_ctype = ctype.lower()
    if "html" not in low_ctype and "text/plain" not in low_ctype:
        return ExtractionResult(
            status="error",
            error=f"Tipo de conteúdo não suportado: {ctype[:60]}",
            latency_s=elapsed,
        )

    page = extract_html(
        resp.body,
        url=resp.final_url,
        content_type=ctype,
        max_chars=max_chars,
    )
    return ExtractionResult(status="ok", page=page, latency_s=elapsed)
