"""Testes das melhorias de engenharia: streaming, modelos, DB, segurança, ferramentas e simulador."""
from io import BytesIO
import json
import logging
import sqlite3
import threading
import time
from urllib.error import HTTPError

import pytest

import config
from config import ConfigError, Settings, load_settings
from core.ai_engine import AICancelledError, AIError, OllamaProvider, SimulatedProvider
from core.assistant import Assistant
from core.memory_analyzer import MemoryAnalyzer
from core.model_manager import ModelManager
from fake_esp32 import SimulatedESP32
from hardware.communication.connection_manager import ConnectionManager, HardwareError
from hardware.communication.message import Message, ProtocolError, decode
from hardware.communication.transport import TransportError
from hardware.communication.wifi_manager import TcpTransport, resolve_local
from hardware.service import HardwareService
from memory.database import Database
from memory.memory_manager import MemoryManager
from tools.registry import Action, ActionError, ActionParam, ActionRegistry, PermissionLevel
from utils.logger import redact_secrets


def _clean_env(monkeypatch, **env):
    monkeypatch.setattr(config, "load_dotenv", lambda *a, **k: None)
    for key in list(config.os.environ):
        if key.startswith(("JARVIS_", "ANTHROPIC_")):
            monkeypatch.delenv(key)
    for key, value in env.items():
        monkeypatch.setenv(key, value)


# --- Configuração ---


def test_config_timeout_float_e_opcoes_ollama(monkeypatch):
    _clean_env(
        monkeypatch,
        JARVIS_TIMEOUT="12.5",
        JARVIS_HARDWARE_TIMEOUT="1.5",
        JARVIS_OLLAMA_URL="http://localhost:11434",
        JARVIS_OLLAMA_TEMPERATURE="0.3",
        JARVIS_OLLAMA_TOP_P="0.9",
        JARVIS_OLLAMA_REPEAT_PENALTY="1.1",
        JARVIS_OLLAMA_STREAM="true",
    )
    settings = load_settings()
    assert settings.timeout == 12.5
    assert settings.hardware_timeout == 1.5
    assert settings.ollama_base_url() == "http://localhost:11434"
    assert settings.ollama_chat_url() == "http://localhost:11434/api/chat"
    assert settings.ollama_temperature == 0.3
    assert settings.ollama_top_p == 0.9
    assert settings.ollama_repeat_penalty == 1.1
    assert settings.ollama_stream is True


@pytest.mark.parametrize("env", [
    {"JARVIS_PROVIDER": "desconhecido"},
    {"JARVIS_OLLAMA_URL": "http://user:pass@localhost:11434"},
    {"JARVIS_OLLAMA_URL": "http://"},
    {"JARVIS_OLLAMA_TEMPERATURE": "5.0"},
    {"JARVIS_OLLAMA_TOP_P": "-0.1"},
    {"JARVIS_OLLAMA_STREAM": "talvez"},
    {"JARVIS_HARDWARE": "wifi", "JARVIS_WIFI_HOST": "192.168.1.10", "JARVIS_DEVICE_TOKEN": "token com espaco 123"},
])
def test_config_rejeita_valores_invalidos(monkeypatch, env):
    _clean_env(monkeypatch, **env)
    with pytest.raises(ConfigError):
        load_settings()


# --- Ollama streaming e saída estruturada ---


class _StreamResponse:
    def __init__(self, lines: list[bytes]):
        self._lines = lines

    def __iter__(self):
        return iter(self._lines)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


class _StreamOpener:
    def __init__(self, lines: list[bytes]):
        self._lines = lines
        self.payload = None

    def open(self, request, timeout):
        self.payload = json.loads(request.data.decode("utf-8"))
        return _StreamResponse(self._lines)


def test_ollama_streaming_completo():
    provider = OllamaProvider(Settings())
    lines = [
        json.dumps({"message": {"content": "Olá, "}, "done": False}).encode() + b"\n",
        json.dumps({"message": {"content": "mundo!"}, "done": False}).encode() + b"\n",
        json.dumps({"message": {"content": ""}, "done": True, "done_reason": "stop"}).encode() + b"\n",
    ]
    provider._opener = _StreamOpener(lines)
    tokens: list[str] = []
    result = provider.generate_stream("sistema", [{"role": "user", "content": "oi"}], on_token=tokens.append)
    assert result == "Olá, mundo!"
    assert tokens == ["Olá, ", "mundo!"]
    assert provider._opener.payload["stream"] is True


def test_ollama_streaming_cancelado_e_interrompido():
    provider = OllamaProvider(Settings())
    cancel = threading.Event()
    lines = [
        json.dumps({"message": {"content": "parte1"}, "done": False}).encode() + b"\n",
        json.dumps({"message": {"content": "parte2"}, "done": True, "done_reason": "stop"}).encode() + b"\n",
    ]
    provider._opener = _StreamOpener(lines)

    def cancel_after_first(_):
        cancel.set()

    with pytest.raises(AICancelledError):
        provider.generate_stream("s", [{"role": "user", "content": "oi"}], cancel_after_first, cancel)

    # Stream sem evento done final é rejeitado (não corrompe histórico).
    provider._opener = _StreamOpener([
        json.dumps({"message": {"content": "incompleto"}, "done": False}).encode() + b"\n",
    ])
    with pytest.raises(AIError, match="interrompida"):
        provider.generate_stream("s", [{"role": "user", "content": "oi"}])


def test_ollama_streaming_chunk_invalido():
    provider = OllamaProvider(Settings())
    provider._opener = _StreamOpener([b"{quebrado\n"])
    with pytest.raises(AIError, match="inválido"):
        provider.generate_stream("s", [{"role": "user", "content": "oi"}])


def test_ollama_erro_http_contexto_excedido():
    provider = OllamaProvider(Settings())

    class _ErrOpener:
        def open(self, request, timeout):
            body = json.dumps({"error": "context length exceeded"}).encode()
            raise HTTPError(request.full_url, 400, "Bad Request", {}, BytesIO(body))

    provider._opener = _ErrOpener()
    with pytest.raises(AIError, match="Contexto excedido"):
        provider.generate("s", [{"role": "user", "content": "oi"}])


def test_ollama_structured_output_validado():
    provider = OllamaProvider(Settings())

    class _JsonOpener:
        def __init__(self, content: str):
            self._content = content

        def open(self, request, timeout):
            payload = {"message": {"content": self._content}, "done": True, "done_reason": "stop"}

            class _Resp:
                def read(self_inner):
                    return json.dumps(payload).encode("utf-8")

                def __enter__(self_inner):
                    return self_inner

                def __exit__(self_inner, *args):
                    pass

            return _Resp()

    provider._opener = _JsonOpener('{"action": "read", "value": 10}')
    assert provider.generate_structured("s", [{"role": "user", "content": "oi"}], {"action": str, "value": int}) == {
        "action": "read",
        "value": 10,
    }
    with pytest.raises(AIError, match="Saída estruturada"):
        provider.generate_structured("s", [{"role": "user", "content": "oi"}], {"value": str})
    provider._opener = _JsonOpener("não é json")
    with pytest.raises(AIError, match="JSON"):
        provider.generate_structured("s", [{"role": "user", "content": "oi"}])


def test_model_manager_status_e_modelos():
    manager = ModelManager("http://localhost:11434")

    def fake_get(path):
        if path == "/api/version":
            return {"version": "0.6.1"}
        if path == "/api/tags":
            return {
                "models": [
                    {
                        "name": "qwen2.5:3b",
                        "size": 1_900_000_000,
                        "details": {"family": "qwen2", "parameter_size": "3B", "quantization_level": "Q4_K_M"},
                    }
                ]
            }
        raise AssertionError(path)

    manager._get_json = fake_get
    status = manager.check_readiness("qwen2.5:3b")
    assert status.available is True
    assert status.model_installed is True
    assert status.version == "0.6.1"

    missing = manager.check_readiness("outro:7b")
    assert missing.available is True
    assert missing.model_installed is False
    assert "ollama pull outro:7b" in missing.error


# --- Memória, migrações, transações e backup ---


def test_migracao_v2_e_transacao_atomica(tmp_path):
    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_path)
    conn.executescript("""
        CREATE TABLE memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL DEFAULT 'geral',
            content TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        INSERT INTO memories (category, content) VALUES ('estudos', 'Python');
    """)
    conn.commit()
    conn.close()

    db = Database(db_path)
    try:
        assert db.schema_version() == 2
        assert db.get_memories() == [(1, "Python")]
        health = db.health_check()
        assert health["ok"] is True
        assert health["memories_count"] == 1

        # Backup online funciona mesmo com conexão aberta.
        backup_path = db.backup_to(tmp_path / "backup.db")
        assert backup_path.exists()
        assert db.delete_memory_and_set_session(999, "nao-deve-gravar") is False
        assert db.get_active_session_id() is None
        assert db.delete_memory_and_set_session(1, "nova-sessao") is True
        assert db.get_memories() == []
        assert db.get_active_session_id() == "nova-sessao"
    finally:
        db.close()


def test_memory_analyzer_ignora_perguntas():
    analyzer = MemoryAnalyzer()
    assert analyzer.analyze("Gosto de eletrônica?") is None
    assert analyzer.analyze("Por que estudo Python?") is None
    assert analyzer.analyze("Qual meu projeto atual?") is None
    assert analyzer.analyze("Sera que gosto de Arduino") is None
    assert analyzer.analyze("Gosto de eletrônica") == ("preferencias", "Gosto de eletrônica")


# --- Segurança e registro de ferramentas ---


def test_redacao_de_segredos_no_log():
    text = "Falha com token=abc12345 e chave sk-ant-api03-1234567890abcdef"
    redacted = redact_secrets(text)
    assert "abc12345" not in redacted
    assert "sk-ant-api03" not in redacted
    assert "[REDACTED" in redacted


def test_lembrar_recusa_credencial_obvia():
    jarvis = Assistant(
        Settings(provider="simulado"),
        SimulatedProvider(),
        MemoryManager(Database(":memory:")),
        logging.getLogger("teste"),
    )
    reply = jarvis.run_command("/lembrar sk-ant-api03-1234567890abcdef")
    assert "Recusado" in reply
    assert jarvis.memory.list_memories() == []


def test_resolve_local_recusa_reservados_e_multicast():
    for addr in ("0.0.0.0", "224.0.0.1", "8.8.8.8"):
        with pytest.raises(TransportError):
            resolve_local(addr, 8765)


def test_message_rejeita_timestamp_negativo_e_aninhamento():
    raw = json.dumps({
        "protocol_version": 1,
        "message_id": "m1",
        "type": "command",
        "source": "jarvis",
        "destination": "esp32",
        "device": "system",
        "action": "ping",
        "timestamp": -1,
    }).encode()
    with pytest.raises(ProtocolError):
        decode(raw)

    deep = {"a": {"b": {"c": {"d": {"e": {"f": {"g": 1}}}}}}}
    raw_deep = json.dumps({
        "protocol_version": 1,
        "message_id": "m2",
        "type": "command",
        "source": "jarvis",
        "destination": "esp32",
        "device": "system",
        "action": "ping",
        "data": deep,
    }).encode()
    with pytest.raises(ProtocolError):
        decode(raw_deep)


def test_registry_permissoes_schema_dedup_e_auditoria():
    calls = []
    reg = ActionRegistry()
    reg.register(Action(
        "sensor.read",
        lambda: "22.0",
        {},
        permission=PermissionLevel.READ,
        description="Lê sensor",
        allow_ai_read=True,
    ))
    reg.register(Action(
        "relay.set",
        lambda on: calls.append(on) or "ok",
        {"on": bool},
        permission=PermissionLevel.SENSITIVE,
        description="Controla relé",
        dedup_window_s=0.5,
    ))
    reg.register(Action(
        "buzzer.beep",
        lambda ms: f"beep {ms}",
        {"ms": int},
        permission=PermissionLevel.CONTROL,
        param_specs={"ms": ActionParam(int, min_value=10, max_value=2000)},
    ))

    # Leitura explicitamente autorizada para IA.
    res = reg.execute_tool("sensor.read", {}, origin="ai")
    assert res.status == "executed" and res.output == "22.0"

    # Ação sensível exige confirmação até para usuário.
    with pytest.raises(ActionError, match="confirmação"):
        reg.execute("relay.set", {"on": True}, origin="user")
    assert reg.execute("relay.set", {"on": True}, origin="user", confirmed=True) == "ok"

    # Duplicata dentro da janela é bloqueada.
    with pytest.raises(ActionError, match="repetida"):
        reg.execute("relay.set", {"on": True}, origin="user", confirmed=True)

    # Limite de schema.
    with pytest.raises(ActionError, match="máximo"):
        reg.execute("buzzer.beep", {"ms": 9999})

    # Validação de proposta JSON da IA.
    action, args = reg.validate_ai_call({"tool": "buzzer.beep", "arguments": {"ms": 200}})
    assert action.name == "buzzer.beep" and args == {"ms": 200}
    with pytest.raises(ActionError):
        reg.validate_ai_call({"tool": "os.system", "arguments": {}})
    with pytest.raises(ActionError):
        reg.validate_ai_call({"tool": "buzzer.beep", "arguments": {"ms": True}})

    assert len(reg.to_json_schema()) == 3
    assert len(reg.audit_log()) >= 4


# --- Simulador completo ESP32 ---


def test_simulador_esp32_pipeline_completo_tcp():
    token = "segredo-local-1234567890"
    sim = SimulatedESP32(token=token, unavailable={"presence"})
    port = sim.start_tcp()
    link = ConnectionManager(
        TcpTransport("127.0.0.1", port),
        token=token,
        timeout=1.5,
        handshake_timeout=2.0,
        retry_delay=0.05,
    )
    hw = HardwareService(link)
    hw.start()
    try:
        assert link.wait_connected(3.0)
        state = hw.status()
        assert state.connected is True
        assert state.firmware == "0.2.0-sim"
        assert "temperature" in state.declared_modules
        assert "presence" in state.unavailable_modules

        diag = hw.diagnostics()
        assert diag["firmware"] == "0.2.0-sim"
        assert set(diag.keys()) == {
            "device_id",
            "firmware",
            "uptime_ms",
            "free_heap",
            "init_errors",
        }
        assert diag["device_id"] == "esp32-sim"
        assert hw.temperature.read().celsius == 24.5
        with pytest.raises(HardwareError, match="unavailable"):
            hw.presence.read()
        hw.display.show("JARVIS OK")
        assert sim.display_text == "JARVIS OK"
        hw.buzzer.beep(120)
        assert sim.beeps == [120]

        # Evento recebido e armazenado no cache.
        sim.emit_event("temperature", "reading", {"value": 25.0, "unit": "C"})
        deadline = time.monotonic() + 2.0
        while hw.last_event("temperature", "reading") is None and time.monotonic() < deadline:
            time.sleep(0.02)
        event = hw.last_event("temperature", "reading")
        assert event is not None and event[1]["value"] == 25.0

        # Desconexão e reconexão automática.
        sim.disconnect_client()
        deadline = time.monotonic() + 3.0
        while link.reconnect_attempts < 1 and time.monotonic() < deadline:
            time.sleep(0.05)
        assert link.wait_connected(3.0)
        assert link.reconnect_attempts >= 1
    finally:
        hw.stop()
        sim.stop_tcp()


def test_comandos_novos_status_diagnostico_memoria(tmp_path):
    settings = Settings(provider="simulado", data_dir=tmp_path)
    jarvis = Assistant(
        settings,
        SimulatedProvider(),
        MemoryManager(Database(tmp_path / "jarvis.db")),
        logging.getLogger("teste"),
    )
    jarvis.run_command("/lembrar Projeto ESP32 com sensor LD2410C")
    assert "ESTADO DO SISTEMA" in jarvis.run_command("/status")
    assert "DIAGNÓSTICO TÉCNICO" in jarvis.run_command("/diagnostico")
    assert "Ferramentas registradas" in jarvis.run_command("/ferramentas")
    assert "apenas com JARVIS_PROVIDER=ollama" in jarvis.run_command("/modelos")
    assert "Hardware desativado" in jarvis.run_command("/hardware")
    assert "LD2410C" in jarvis.run_command("/memoria buscar esp32")
    assert "exportada" in jarvis.run_command("/memoria exportar")
    assert "Backup" in jarvis.run_command("/memoria backup")
