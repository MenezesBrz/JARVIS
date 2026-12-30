"""Servidor HTTP JSON local (stdlib) como fundação da API Mobile Companion.

Características de segurança obrigatórias:
- Escuta apenas em loopback (127.0.0.1) por padrão; bind não-loopback exige allow_lan=True.
- Autenticação via header `Authorization: Bearer <token>` (mín. 16 chars ASCII) com
  comparação em tempo constante (`hmac.compare_digest`).
- Limite estrito de payload (64 KB).
- Nunca expõe Ollama nem a porta TCP 8765 da ESP32 diretamente.
- Todas as execuções passam por `ToolOrchestrator` / `ActionRegistry`.
- Sem TLS embutido: para uso fora de loopback, usar túnel VPN/TLS reverso.
"""
from dataclasses import asdict, is_dataclass
from enum import Enum
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
from pathlib import Path
import ssl
import threading
from typing import Any

MAX_BODY_BYTES = 65_536
MIN_TOKEN_LEN = 16


class _StrictHTTPServer(ThreadingHTTPServer):
    """Impede sequestro silencioso de porta no Windows (SO_REUSEADDR)."""

    allow_reuse_address = False


class MobileAPIError(Exception):
    """Configuração inválida do servidor Mobile API."""


def _validate_bind(host: str, allow_lan: bool) -> None:
    try:
        ip = ipaddress.ip_address(host)
    except ValueError as error:
        raise MobileAPIError(f"Host inválido: {host}") from error
    if not ip.is_loopback and not allow_lan:
        raise MobileAPIError(
            "Bind fora de loopback recusado por padrão. Use 127.0.0.1 ou allow_lan=True."
        )
    if ip.is_global:
        raise MobileAPIError("Bind em endereço público/internet não é permitido.")


def _validate_token(token: str) -> None:
    if (
        not isinstance(token, str)
        or len(token) < MIN_TOKEN_LEN
        or not token.isascii()
        or any(c.isspace() or ord(c) < 32 for c in token)
    ):
        raise MobileAPIError(
            f"api_token precisa ter ao menos {MIN_TOKEN_LEN} caracteres ASCII sem espaços."
        )


def _json_safe(obj: Any) -> Any:
    if isinstance(obj, Enum):
        return obj.value
    if is_dataclass(obj) and not isinstance(obj, type):
        return {k: _json_safe(v) for k, v in asdict(obj).items()}
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    if hasattr(obj, "__dict__") and not isinstance(obj, type):
        return {k: _json_safe(v) for k, v in obj.__dict__.items()}
    return obj


class MobileAPIServer:
    """API REST mínima e testável sobre os contratos existentes do JARVIS Core."""

    def __init__(
        self,
        *,
        assistant,
        orchestrator=None,
        hardware_registry=None,
        api_token: str,
        host: str = "127.0.0.1",
        port: int = 0,
        allow_lan: bool = False,
        tls_certfile: str | Path | None = None,
        tls_keyfile: str | Path | None = None,
    ) -> None:
        _validate_bind(host, allow_lan)
        _validate_token(api_token)
        if bool(tls_certfile) != bool(tls_keyfile):
            raise MobileAPIError("Para habilitar TLS, forneça tls_certfile e tls_keyfile juntos.")
        self._tls_context: ssl.SSLContext | None = None
        if tls_certfile and tls_keyfile:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            try:
                ctx.load_cert_chain(certfile=str(tls_certfile), keyfile=str(tls_keyfile))
            except (OSError, ssl.SSLError) as error:
                raise MobileAPIError(f"Certificado/chave TLS inválido: {error}") from error
            self._tls_context = ctx
        self._assistant = assistant
        self._orchestrator = orchestrator
        self._hardware_registry = hardware_registry
        self._token_bytes = api_token.encode("ascii")
        self.host = host
        self.requested_port = port
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def port(self) -> int:
        return int(self._server.server_address[1]) if self._server else 0

    def _is_authorized(self, header_value: str | None) -> bool:
        if not header_value or not header_value.startswith("Bearer "):
            return False
        provided = header_value[7:].strip().encode("utf-8", "replace")
        return hmac.compare_digest(provided, self._token_bytes)

    def _make_handler(self):
        api = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args) -> None:  # noqa: A002
                pass  # evita vazar headers/tokens em stdout

            def _send_json(self, code: int, payload: dict) -> None:
                body = json.dumps(_json_safe(payload), ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def _read_json(self) -> tuple[dict | None, tuple[int, str] | None]:
                raw_len = self.headers.get("Content-Length")
                if raw_len is None or not raw_len.isdigit():
                    return None, (400, "Content-Length inválido ou ausente.")
                length = int(raw_len)
                if length > MAX_BODY_BYTES:
                    return None, (413, "Payload excede o limite de 64 KB.")
                raw = self.rfile.read(length) if length > 0 else b"{}"
                try:
                    data = json.loads(raw.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    return None, (400, "JSON inválido.")
                if not isinstance(data, dict):
                    return None, (400, "Esperado objeto JSON.")
                return data, None

            def _require_auth(self) -> bool:
                if not api._is_authorized(self.headers.get("Authorization")):
                    self._send_json(401, {"error": "unauthorized", "message": "Token ausente ou inválido."})
                    return False
                return True

            def do_GET(self) -> None:  # noqa: N802
                if self.path == "/v1/health":
                    self._send_json(200, {"status": "ok", "api_version": 1})
                    return
                if not self._require_auth():
                    return
                if self.path == "/v1/status":
                    snap = api._assistant.system_status()
                    self._send_json(200, {"status": snap})
                    return
                if self.path == "/v1/hardware":
                    devices = (
                        api._hardware_registry.to_dicts()
                        if api._hardware_registry is not None
                        else []
                    )
                    self._send_json(200, {"devices": devices})
                    return
                if self.path == "/v1/tools/pending":
                    pending = (
                        api._orchestrator.pending_requests()
                        if api._orchestrator is not None
                        else []
                    )
                    self._send_json(200, {"pending": pending})
                    return
                self._send_json(404, {"error": "not_found", "message": "Endpoint desconhecido."})

            def do_POST(self) -> None:  # noqa: N802
                if not self._require_auth():
                    return
                body, err = self._read_json()
                if err is not None:
                    self._send_json(err[0], {"error": "invalid_request", "message": err[1]})
                    return
                assert body is not None

                if self.path == "/v1/chat":
                    message = body.get("message")
                    if not isinstance(message, str) or not message.strip():
                        self._send_json(400, {"error": "invalid_params", "message": "Campo 'message' obrigatório."})
                        return
                    try:
                        reply = api._assistant.ask(message.strip())
                    except Exception as error:
                        self._send_json(502, {"error": "ai_error", "message": str(error)})
                        return
                    self._send_json(200, {"reply": reply})
                    return

                if self.path == "/v1/commands":
                    if api._orchestrator is None:
                        self._send_json(503, {"error": "unavailable", "message": "Orquestrador indisponível."})
                        return
                    res = api._orchestrator.propose_ai_call(body, reason="Solicitado via Mobile API")
                    code = 200 if res.status in {"executed", "awaiting_confirmation"} else 400
                    self._send_json(code, res)
                    return

                if self.path in ("/v1/tools/confirm", "/v1/tools/reject"):
                    if api._orchestrator is None:
                        self._send_json(503, {"error": "unavailable", "message": "Orquestrador indisponível."})
                        return
                    req_id = body.get("request_id")
                    if not isinstance(req_id, str) or not req_id.strip():
                        self._send_json(400, {"error": "invalid_params", "message": "Campo 'request_id' obrigatório."})
                        return
                    res = (
                        api._orchestrator.confirm(req_id.strip())
                        if self.path.endswith("/confirm")
                        else api._orchestrator.reject(req_id.strip())
                    )
                    code = 200 if res.status == "executed" or "recusada" in res.message else 404
                    self._send_json(code, res)
                    return

                self._send_json(404, {"error": "not_found", "message": "Endpoint desconhecido."})

        return _Handler

    def start(self) -> int:
        if self._server is not None:
            return self.port
        self._server = _StrictHTTPServer((self.host, self.requested_port), self._make_handler())
        if self._tls_context is not None:
            self._server.socket = self._tls_context.wrap_socket(self._server.socket, server_side=True)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self.port

    def stop(self) -> None:
        server, thread = self._server, self._thread
        self._server = None
        self._thread = None
        if server is not None:
            server.shutdown()
            server.server_close()
        if thread is not None:
            thread.join(timeout=2.0)
