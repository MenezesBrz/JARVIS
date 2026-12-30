"""Validação estrita de URLs externas, proteção SSRF e IP pinning em nível de conexão.

Escopo:
- Destinado a URLs ARBITRÁRIAS retornadas por buscas web.
- O endpoint SearXNG explicitamente configurado pelo administrador no `.env`
  NÃO passa por esta restrição (pode operar em loopback/LAN local).

Mitigação de DNS rebinding:
- A conexão `http.client` (`_PinnedHTTPConnection` / `_PinnedHTTPSConnection`)
  abre o socket TCP diretamente para o endereço IP público validado (`pinned_ip`),
  em vez de repetir a resolução DNS durante `connect()`.
- Em HTTPS, SNI e verificação de certificado TLS usam o `hostname` original.
- Cada redirecionamento HTTP (301/302/303/307/308) é revalidado de forma independente.
"""
from collections.abc import Callable
from dataclasses import dataclass
import http.client
import ipaddress
import re
import socket
import ssl
import threading
from urllib.parse import urljoin, urlparse, urlunparse

ALLOWED_SCHEMES = frozenset({"http", "https"})
REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_BLOCKED_HOST_SUFFIXES = (".localhost", ".local", ".internal", ".arpa")
_BLOCKED_EXACT_HOSTS = frozenset({
    "localhost",
    "metadata.google.internal",
    "metadata.goog",
    "kubernetes.default.svc",
})
_CGNAT_NET = ipaddress.ip_network("100.64.0.0/10")
_METADATA_IPS = frozenset({
    ipaddress.ip_address("169.254.169.254"),
    ipaddress.ip_address("169.254.170.2"),
    ipaddress.ip_address("fd00:ec2::254"),
})
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")

ResolverFn = Callable[[str, int, int, int], list]


class URLSecurityError(Exception):
    """URL bloqueada por política de segurança (SSRF, esquema, credenciais, etc.)."""


@dataclass(frozen=True)
class ValidatedURL:
    url: str
    scheme: str
    hostname: str
    port: int
    path_and_query: str
    resolved_ips: tuple[str, ...]
    pinned_ip: str


@dataclass(frozen=True)
class FetchResponse:
    url: str
    final_url: str
    status: int
    headers: dict[str, str]
    body: bytes
    redirects: tuple[str, ...] = ()
    pinned_ip: str = ""


def is_public_ip(raw_ip: str | ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Retorna True somente se o IP for roteável publicamente (bloqueia internos/reservados)."""
    try:
        ip = raw_ip if isinstance(raw_ip, (ipaddress.IPv4Address, ipaddress.IPv6Address)) else ipaddress.ip_address(raw_ip)
    except ValueError:
        return False

    # Trata IPv4-mapped IPv6 (ex.: ::ffff:127.0.0.1) avaliando o IPv4 subjacente.
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped

    if ip in _METADATA_IPS:
        return False
    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    ):
        return False
    if isinstance(ip, ipaddress.IPv4Address) and ip in _CGNAT_NET:
        return False
    return bool(ip.is_global)


def _normalize_host(hostname: str) -> str:
    host = hostname.strip().lower().rstrip(".")
    if not host or any(c.isspace() for c in host):
        raise URLSecurityError("Hostname inválido ou vazio.")
    if host in _BLOCKED_EXACT_HOSTS or any(host.endswith(suf) for suf in _BLOCKED_HOST_SUFFIXES):
        raise URLSecurityError(f"Host interno bloqueado: {host}.")
    return host


def normalize_and_validate_url(
    raw_url: str,
    *,
    resolver: ResolverFn | None = None,
) -> ValidatedURL:
    """Normaliza uma URL externa e valida esquema, host e todos os IPs resolvidos."""
    if not isinstance(raw_url, str) or not raw_url.strip():
        raise URLSecurityError("URL vazia.")
    cleaned = raw_url.strip()
    if _CONTROL_CHARS.search(cleaned):
        raise URLSecurityError("URL contém caracteres de controle.")

    try:
        parsed = urlparse(cleaned)
    except ValueError as exc:
        raise URLSecurityError("URL malformada.") from exc

    scheme = parsed.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise URLSecurityError(f"Esquema não permitido: {scheme or '(vazio)'}. Use http ou https.")
    if parsed.username is not None or parsed.password is not None:
        raise URLSecurityError("URLs com credenciais embutidas são bloqueadas.")
    if not parsed.hostname:
        raise URLSecurityError("URL sem hostname.")

    try:
        port = parsed.port
    except ValueError as exc:
        raise URLSecurityError("Porta inválida na URL.") from exc
    if port is None:
        port = 443 if scheme == "https" else 80
    if not 1 <= port <= 65535:
        raise URLSecurityError("Porta fora do intervalo permitido (1-65535).")

    hostname = _normalize_host(parsed.hostname)
    path = parsed.path or "/"
    netloc = f"[{hostname}]" if ":" in hostname else hostname
    if (scheme == "http" and port != 80) or (scheme == "https" and port != 443):
        netloc = f"{netloc}:{port}"
    normalized = urlunparse((scheme, netloc, path, parsed.params, parsed.query, ""))
    path_and_query = f"{path}?{parsed.query}" if parsed.query else path

    # Primeiro verifica se é IP literal.
    resolved_ips: list[str] = []
    try:
        literal = ipaddress.ip_address(hostname)
    except ValueError:
        literal = None

    if literal is not None:
        if not is_public_ip(literal):
            raise URLSecurityError(f"Endereço IP não público bloqueado: {literal}.")
        resolved_ips.append(str(literal))
    else:
        dns_fn = resolver or socket.getaddrinfo
        try:
            infos = dns_fn(hostname, port, socket.AF_UNSPEC, socket.SOCK_STREAM)
        except (OSError, UnicodeError) as exc:
            raise URLSecurityError(f"Falha ao resolver DNS para {hostname}.") from exc
        if not infos:
            raise URLSecurityError(f"Nenhum endereço DNS encontrado para {hostname}.")
        for info in infos:
            addr = info[4][0]
            if not is_public_ip(addr):
                raise URLSecurityError(
                    f"DNS de {hostname} resolveu para endereço não público ({addr})."
                )
            if addr not in resolved_ips:
                resolved_ips.append(addr)

    return ValidatedURL(
        url=normalized,
        scheme=scheme,
        hostname=hostname,
        port=port,
        path_and_query=path_and_query,
        resolved_ips=tuple(resolved_ips),
        pinned_ip=resolved_ips[0],
    )


class _PinnedHTTPConnection(http.client.HTTPConnection):
    """Abre socket TCP diretamente no IP validado (evita segunda consulta DNS)."""

    def __init__(self, pinned_ip: str, host: str, port: int, timeout: float) -> None:
        super().__init__(host=host, port=port, timeout=timeout)
        self._pinned_ip = pinned_ip

    def connect(self) -> None:
        self.sock = socket.create_connection(
            (self._pinned_ip, self.port),
            self.timeout,
            self.source_address,
        )
        if self._tunnel_host:
            self._tunnel()


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """Conecta no IP validado, preservando SNI e verificação de certificado para o hostname."""

    def __init__(
        self,
        pinned_ip: str,
        host: str,
        port: int,
        timeout: float,
        context: ssl.SSLContext | None = None,
    ) -> None:
        ctx = context or ssl.create_default_context()
        super().__init__(host=host, port=port, timeout=timeout, context=ctx)
        self._pinned_ip = pinned_ip
        self._tls_hostname = host

    def connect(self) -> None:
        raw_sock = socket.create_connection(
            (self._pinned_ip, self.port),
            self.timeout,
            self.source_address,
        )
        try:
            self.sock = self._context.wrap_socket(
                raw_sock,
                server_hostname=self._tls_hostname,
            )
        except Exception:
            raw_sock.close()
            raise


ConnectionFactory = Callable[[ValidatedURL, float], http.client.HTTPConnection]


def _default_connection_factory(validated: ValidatedURL, timeout: float) -> http.client.HTTPConnection:
    if validated.scheme == "https":
        return _PinnedHTTPSConnection(
            validated.pinned_ip,
            validated.hostname,
            validated.port,
            timeout=timeout,
        )
    return _PinnedHTTPConnection(
        validated.pinned_ip,
        validated.hostname,
        validated.port,
        timeout=timeout,
    )


def _read_bounded(resp: http.client.HTTPResponse, max_bytes: int, cancel_event: threading.Event | None) -> bytes:
    cl_header = resp.getheader("Content-Length")
    if cl_header:
        try:
            if int(cl_header.strip()) > max_bytes:
                raise URLSecurityError(f"Resposta excede limite de {max_bytes} bytes.")
        except ValueError:
            pass
    chunks: list[bytes] = []
    total = 0
    while True:
        if cancel_event is not None and cancel_event.is_set():
            raise URLSecurityError("Download cancelado.")
        chunk = resp.read(min(16384, max_bytes + 1 - total))
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise URLSecurityError(f"Resposta excede limite de {max_bytes} bytes.")
        chunks.append(chunk)
    return b"".join(chunks)


def fetch_url_safely(
    url: str,
    *,
    timeout: float = 8.0,
    max_bytes: int = 1_000_000,
    max_redirects: int = 5,
    headers: dict[str, str] | None = None,
    cancel_event: threading.Event | None = None,
    resolver: ResolverFn | None = None,
    connection_factory: ConnectionFactory | None = None,
) -> FetchResponse:
    """Baixa uma URL externa com IP pinning, validação de redirects e limite de bytes."""
    if timeout <= 0:
        raise ValueError("timeout deve ser maior que zero.")
    if max_bytes <= 0:
        raise ValueError("max_bytes deve ser maior que zero.")

    req_headers = {
        "User-Agent": "JARVIS-ARIA/3.0 (Local-First Research Assistant)",
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.1",
        "Accept-Encoding": "identity",
    }
    if headers:
        for k, v in headers.items():
            # Evita sobrescrever Host ou injetar CR/LF.
            if k.lower() != "host" and "\r" not in v and "\n" not in v:
                req_headers[k] = v

    factory = connection_factory or _default_connection_factory
    current_url = url
    redirects: list[str] = []

    for hop in range(max_redirects + 1):
        if cancel_event is not None and cancel_event.is_set():
            raise URLSecurityError("Download cancelado.")

        validated = normalize_and_validate_url(current_url, resolver=resolver)
        conn = factory(validated, timeout)
        try:
            host_header = (
                validated.hostname
                if (validated.scheme == "http" and validated.port == 80)
                or (validated.scheme == "https" and validated.port == 443)
                else f"{validated.hostname}:{validated.port}"
            )
            send_headers = {**req_headers, "Host": host_header}
            conn.request("GET", validated.path_and_query, headers=send_headers)
            resp = conn.getresponse()
            status = int(resp.status)
            resp_headers = {k.lower(): v for k, v in resp.getheaders()}

            if status in REDIRECT_STATUSES:
                location = resp_headers.get("location", "").strip()
                if not location:
                    raise URLSecurityError(f"Redirecionamento HTTP {status} sem cabeçalho Location.")
                if hop >= max_redirects:
                    raise URLSecurityError(f"Limite de redirecionamentos ({max_redirects}) excedido.")
                next_url = urljoin(validated.url, location)
                redirects.append(next_url)
                current_url = next_url
                continue

            body = _read_bounded(resp, max_bytes, cancel_event)
            return FetchResponse(
                url=url,
                final_url=validated.url,
                status=status,
                headers=resp_headers,
                body=body,
                redirects=tuple(redirects),
                pinned_ip=validated.pinned_ip,
            )
        finally:
            try:
                conn.close()
            except OSError:
                pass

    raise URLSecurityError(f"Limite de redirecionamentos ({max_redirects}) excedido.")
