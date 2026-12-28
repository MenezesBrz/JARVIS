"""Regressões da auditoria. Usam o SDK real contra um servidor local falso."""
import json
import logging
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import anthropic
import pytest

import config
import main
from config import ConfigError, Settings, load_settings
from core.ai_engine import AIError, AnthropicProvider, SimulatedProvider, create_provider
from core.assistant import Assistant
from memory.database import Database
from memory.memory_manager import MemoryManager

MSG = [{"role": "user", "content": "oi"}]


def make(provider=None, path=":memory:"):
    return Assistant(Settings(), provider or SimulatedProvider(),
                     MemoryManager(Database(path)), logging.getLogger("teste"))


def replying(text):
    provider = SimulatedProvider()
    provider.generate = lambda system, messages: text
    return provider


@pytest.fixture
def api():
    state = SimpleNamespace(status=200, body=None, request=None)

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            state.request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            payload = state.body or (
                {"type": "error", "error": {"type": "x", "message": "detalhe"}}
                if state.status != 200 else
                {"id": "m", "type": "message", "role": "assistant", "model": "x",
                 "content": [{"type": "text", "text": "ok"}], "stop_reason": "end_turn",
                 "usage": {"input_tokens": 1, "output_tokens": 1}})
            data = json.dumps(payload).encode()
            self.send_response(state.status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    client = anthropic.Anthropic(api_key="teste", max_retries=0,
                                 base_url=f"http://127.0.0.1:{server.server_port}")
    state.provider = AnthropicProvider(Settings(), client=client)
    yield state
    server.shutdown()
    server.server_close()


def test_formato_da_requisicao(api):
    assert api.provider.generate("sistema", MSG) == "ok"
    assert set(api.request) == {"model", "max_tokens", "system", "messages"}
    assert api.request["model"] == "claude-sonnet-5-6"


@pytest.mark.parametrize("status,expected", [
    (400, "detalhe"), (401, "Chave"), (402, "cobrança"), (403, "permissão"),
    (404, "não encontrado"), (413, "/limpar"), (429, "Limite"),
    (500, "problemas"), (504, "demorou"), (529, "sobrecarregada")])
def test_erros_http(api, status, expected):
    api.status = status
    with pytest.raises(AIError, match=expected):
        api.provider.generate("s", MSG)


@pytest.mark.parametrize("response,expected", [
    ("<html>", "formato"),
    (SimpleNamespace(content=None, stop_reason="end_turn"), "formato"),
    (SimpleNamespace(content=[], stop_reason="max_tokens"), "JARVIS_MAX_TOKENS"),
    (SimpleNamespace(content=[], stop_reason="refusal"), "recusou")])
def test_respostas_invalidas(response, expected):
    client = SimpleNamespace(messages=SimpleNamespace(create=lambda **k: response))
    with pytest.raises(AIError, match=expected):
        AnthropicProvider(Settings(), client=client).generate("s", MSG)


@pytest.mark.parametrize("command,expected", [
    ("/esquecer " + "9" * 30, "Uso"), ("/esquecer abc", "Uso"), ("/esquecer 7", "Não encontrei"),
    ("/memórias", "Nenhuma"), ("/lembrar\tx", "número 1"), ("/lembrar", "Uso"),
    ("/lembrar " + "a" * 1001, "longo"), ("/", "desconhecido")])
def test_comandos_limite(command, expected):
    assert expected in make().run_command(command)


def test_duplicada_e_limpar():
    jarvis = make()
    jarvis.run_command("/lembrar x")
    assert "já está" in jarvis.run_command("/lembrar x")
    jarvis.ask("oi")
    jarvis.run_command("/limpar")
    assert len(jarvis.conversation) == 0
    assert jarvis.memory.facts_for_prompt() == ["x"]


def test_historico_fica_no_disco_e_e_retomado(tmp_path):
    path = tmp_path / "h.db"

    primeira_instancia = make(path=path)
    primeira_instancia.ask("guardar")

    session_id = primeira_instancia.conversation.session_id

    rows = sqlite3.connect(path).execute(
        "SELECT role FROM messages ORDER BY id"
    ).fetchall()

    assert rows == [("user",), ("assistant",)]

    segunda_instancia = make(path=path)

    assert len(segunda_instancia.conversation) == 2
    assert segunda_instancia.conversation.session_id == session_id


def test_falha_ao_salvar_avisa():
    jarvis = make()
    def fail(*args):
        raise sqlite3.OperationalError("disco cheio")
    jarvis.memory.save_exchange = fail
    assert "não foi salva" in jarvis.ask("oi")


def test_outra_thread():
    jarvis, result = make(), []
    worker = threading.Thread(target=lambda: result.append(jarvis.ask("oi")))
    worker.start()
    worker.join()
    assert result and "simulação" in result[0]


def test_saneamento_de_texto():
    assert make(replying("a\x1b]0;t\x07b\ud800")).ask("oi \udcff") == "a]0;tb?"


@pytest.mark.parametrize("name,value", [
    ("JARVIS_MAX_TOKENS", "²"), ("JARVIS_MAX_TOKENS", "999999"), ("JARVIS_TIMEOUT", "0"),
    ("JARVIS_HISTORY_LIMIT", "abc"), ("JARVIS_LOG_LEVEL", "BASIC_FORMAT")])
def test_configuracao_invalida(monkeypatch, name, value):
    monkeypatch.setattr(config, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setenv(name, value)
    with pytest.raises(ConfigError):
        load_settings()


def test_chave_anthropic_invalida_bloqueia_apenas_quando_anthropic_ativo(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setenv("JARVIS_PROVIDER", "ollama")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "“chave”")
    assert load_settings().provider == "ollama"

    monkeypatch.setenv("JARVIS_PROVIDER", "anthropic")
    with pytest.raises(ConfigError):
        load_settings()


def test_chave_fora_do_repr_e_provedor_desconhecido():
    assert "segredo" not in repr(Settings(api_key="segredo"))
    with pytest.raises(ConfigError):
        create_provider(Settings(provider="outro"))


def test_ctrl_c_cancela_so_a_solicitacao(monkeypatch, capsys):
    jarvis = make()
    def interrupt(_):
        raise KeyboardInterrupt
    jarvis.ask = interrupt
    inputs = iter(["oi", "sair"])
    monkeypatch.setattr(main.console, "input", lambda *a: next(inputs))
    main.chat_loop(jarvis)
    assert jarvis.should_exit
    assert "cancelada" in capsys.readouterr().out
