"""Testes J.A.R.V.I.S. 2.1: auditoria extra, estado simulado vs físico e Mobile API."""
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
from fake_esp32 import FakeTransport
from hardware.communication.connection_manager import ConnectionManager
from hardware.peripherals import build_inventory_registry
from hardware.service import HardwareService
from memory.database import Database
from memory.memory_manager import MemoryManager
from tools.registry import Action, ActionRegistry, PermissionLevel

TOKEN = "mobile-api-test-token-12345"


def _http(url: str, method: str = "GET", token: str | None = None, body: dict | bytes | None = None):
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


def test_hardware_service_distingue_simulado_e_erro():
    link = ConnectionManager(FakeTransport(), timeout=0.5, handshake_timeout=1.0, retry_delay=0.05)
    hw_sim = HardwareService(link, simulated=True)
    hw_sim.start()
    try:
        assert link.wait_connected(2.0)
        st = hw_sim.status()
        assert st.simulated is True
        assert st.state == "simulated"
    finally:
        hw_sim.stop()

    # Desconectado com erro -> estado "error"
    link_err = ConnectionManager(FakeTransport())
    link_err.last_error = "falha simulada"
    hw_err = HardwareService(link_err, simulated=False)
    st_err = hw_err.status()
    assert st_err.simulated is False
    assert st_err.state == "error"


def test_orchestrator_audita_request_id_invalido():
    reg = ActionRegistry()
    orch = ToolOrchestrator(reg)
    assert orch.confirm("inexistente").status == "rejected"
    assert orch.reject("inexistente").status == "rejected"
    statuses = [e.status for e in reg.audit_log()]
    assert statuses == ["rejected_unknown_request", "rejected_unknown_request"]


def test_mobile_api_seguranca_de_configuracao():
    assistant = Assistant(
        Settings(provider="simulado"),
        SimulatedProvider(),
        MemoryManager(Database(":memory:")),
        logging.getLogger("test_api"),
    )
    with pytest.raises(MobileAPIError, match="loopback"):
        MobileAPIServer(assistant=assistant, api_token=TOKEN, host="192.168.1.50")
    with pytest.raises(MobileAPIError, match="público"):
        MobileAPIServer(assistant=assistant, api_token=TOKEN, host="8.8.8.8", allow_lan=True)
    with pytest.raises(MobileAPIError, match="caracteres"):
        MobileAPIServer(assistant=assistant, api_token="curto")


def test_mobile_api_endpoints_e_permissoes():
    assistant = Assistant(
        Settings(provider="simulado"),
        SimulatedProvider(),
        MemoryManager(Database(":memory:")),
        logging.getLogger("test_api"),
    )
    reg = ActionRegistry()
    executed = []
    reg.register(Action("sensor.ping", lambda: "pong", {}, permission=PermissionLevel.READ, allow_ai_read=True))
    reg.register(Action("display.show", lambda text: executed.append(text) or f"ok:{text}",
                        {"text": str}, permission=PermissionLevel.CONTROL, needs_confirmation=True))
    orch = ToolOrchestrator(reg)
    hw_reg = build_inventory_registry(None, simulated=False)

    server = MobileAPIServer(
        assistant=assistant,
        orchestrator=orch,
        hardware_registry=hw_reg,
        api_token=TOKEN,
        host="127.0.0.1",
        port=0,
    )
    port = server.start()
    base = f"http://127.0.0.1:{port}"
    try:
        # Liveness público mínimo
        code, data = _http(f"{base}/v1/health")
        assert code == 200 and data["status"] == "ok"

        # Endpoints protegidos exigem token válido
        assert _http(f"{base}/v1/status")[0] == 401
        assert _http(f"{base}/v1/status", token="errado")[0] == 401

        # Status e hardware
        code, st = _http(f"{base}/v1/status", token=TOKEN)
        assert code == 200 and st["status"]["provider_mode"] == "simulado"
        code, hw = _http(f"{base}/v1/hardware", token=TOKEN)
        assert code == 200 and any(d["name"] == "esp32_main" for d in hw["devices"])

        # Chat
        code, chat = _http(f"{base}/v1/chat", "POST", TOKEN, {"message": "olá"})
        assert code == 200 and "olá" in chat["reply"]

        # Comando READ permitido
        code, cmd_ok = _http(f"{base}/v1/commands", "POST", TOKEN, {"tool": "sensor.ping", "arguments": {}})
        assert code == 200 and cmd_ok["status"] == "executed"

        # Comando CONTROL exige confirmação explícita
        code, pending_cmd = _http(f"{base}/v1/commands", "POST", TOKEN,
                                  {"tool": "display.show", "arguments": {"text": "Oi"}})
        assert code == 200 and pending_cmd["status"] == "awaiting_confirmation"
        req_id = pending_cmd["pending"]["request_id"]
        assert executed == []

        code, plist = _http(f"{base}/v1/tools/pending", token=TOKEN)
        assert code == 200 and len(plist["pending"]) == 1

        code, conf = _http(f"{base}/v1/tools/confirm", "POST", TOKEN, {"request_id": req_id})
        assert code == 200 and conf["status"] == "executed"
        assert executed == ["Oi"]

        # JSON inválido, payload grande e 404
        assert _http(f"{base}/v1/chat", "POST", TOKEN, b"{quebrado")[0] == 400
        assert _http(f"{base}/v1/chat", "POST", TOKEN, b"x" * 70_000)[0] == 413
        assert _http(f"{base}/v1/nao_existe", token=TOKEN)[0] == 404
    finally:
        server.stop()
