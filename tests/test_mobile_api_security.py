"""Testes dedicados de segurança e robustez da Mobile API (J.A.R.V.I.S. 2.1.1)."""
import json
import logging
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from api.server import MobileAPIError, MobileAPIServer
from config import Settings
from core.ai_engine import SimulatedProvider
from core.assistant import Assistant
from core.tool_orchestrator import ToolOrchestrator
from memory.database import Database
from memory.memory_manager import MemoryManager
from tools.registry import Action, ActionRegistry, PermissionLevel

TOKEN = "sec-val-token-0123456789"


def _req(url: str, method: str = "GET", token: str | None = None, body: dict | bytes | None = None):
    headers = {}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if isinstance(body, dict):
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif isinstance(body, bytes):
        data = body
        headers["Content-Type"] = "application/json"
    req = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def _make_server():
    assistant = Assistant(
        Settings(provider="simulado"),
        SimulatedProvider(),
        MemoryManager(Database(":memory:")),
        logging.getLogger("sec_api"),
    )
    reg = ActionRegistry()
    executed = []
    reg.register(Action("display.show", lambda text: executed.append(("display", text)) or "ok",
                        {"text": str}, permission=PermissionLevel.CONTROL, needs_confirmation=True))
    reg.register(Action("relay.set", lambda on: executed.append(("relay", on)) or "ok",
                        {"on": bool}, permission=PermissionLevel.SENSITIVE))
    orch = ToolOrchestrator(reg)
    server = MobileAPIServer(assistant=assistant, orchestrator=orch, api_token=TOKEN, host="127.0.0.1", port=0)
    return server, orch, reg, executed


def test_mobile_api_sensitive_control_e_confirmacao_repetida():
    server, _, reg, executed = _make_server()
    port = server.start()
    base = f"http://127.0.0.1:{port}"
    try:
        # Token ausente / inválido
        assert _req(f"{base}/v1/commands", "POST", None, {"tool": "relay.set", "arguments": {"on": True}})[0] == 401
        assert _req(f"{base}/v1/commands", "POST", "bad", {"tool": "relay.set", "arguments": {"on": True}})[0] == 401

        # Ferramenta desconhecida
        assert _req(f"{base}/v1/commands", "POST", TOKEN, {"tool": "shell.exec", "arguments": {}})[0] == 400

        # Fluxo SENSITIVE -> confirmação -> repetição bloqueada (404)
        code, data = _req(f"{base}/v1/commands", "POST", TOKEN, {"tool": "relay.set", "arguments": {"on": True}})
        assert code == 200 and data["status"] == "awaiting_confirmation"
        rid = data["pending"]["request_id"]
        assert executed == []

        code, conf1 = _req(f"{base}/v1/tools/confirm", "POST", TOKEN, {"request_id": rid})
        assert code == 200 and conf1["status"] == "executed"
        assert executed == [("relay", True)]

        code, conf2 = _req(f"{base}/v1/tools/confirm", "POST", TOKEN, {"request_id": rid})
        assert code == 404 and conf2["status"] == "rejected"

        # JSON inválido e payload > 64 KB
        assert _req(f"{base}/v1/commands", "POST", TOKEN, b"{bad")[0] == 400
        assert _req(f"{base}/v1/commands", "POST", TOKEN, b"a" * 70_000)[0] == 413

        # Auditoria registra desconhecida, executada e confirmação repetida
        statuses = [e.status for e in reg.audit_log()]
        assert "rejected_unknown_tool" in statuses
        assert "executed" in statuses
        assert "rejected_unknown_request" in statuses
    finally:
        server.stop()
        server.stop()  # shutdown idempotente


def test_mobile_api_conflito_de_porta_e_restricao_bind():
    server1, _, _, _ = _make_server()
    port = server1.start()
    try:
        server2, _, _, _ = _make_server()
        server2.requested_port = port
        with pytest.raises(OSError):
            server2.start()
    finally:
        server1.stop()

    assistant = Assistant(
        Settings(provider="simulado"),
        SimulatedProvider(),
        MemoryManager(Database(":memory:")),
        logging.getLogger("sec_api"),
    )
    with pytest.raises(MobileAPIError):
        MobileAPIServer(assistant=assistant, api_token=TOKEN, host="10.0.0.5", allow_lan=False)
    with pytest.raises(MobileAPIError):
        MobileAPIServer(assistant=assistant, api_token=TOKEN, host="1.1.1.1", allow_lan=True)
