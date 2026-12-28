"""Regressões dos problemas encontrados nesta auditoria."""
import logging
import sqlite3
import threading

import pytest

import config
from config import ConfigError, Settings, load_settings
from core.ai_engine import AIError, OllamaProvider, SimulatedProvider
from core.assistant import Assistant
from core.conversation import Conversation
from memory.database import Database
from memory.memory_manager import MAX_PROMPT_CHARS, MemoryManager


def make(path=":memory:", **settings):
    return Assistant(Settings(**settings), SimulatedProvider(),
                     MemoryManager(Database(path)), logging.getLogger("teste"))


def broken(*args):
    raise sqlite3.OperationalError("disco cheio")


def test_falha_ao_salvar_nao_entra_na_ram():
    jarvis = make()
    jarvis.memory.save_exchange = broken
    jarvis.ask("oi")
    assert len(jarvis.conversation) == 0


@pytest.mark.parametrize("command", ["/limpar", "/esquecer 1"])
def test_falha_no_banco_nao_deixa_estado_parcial(command):
    jarvis = make()
    jarvis.run_command("/lembrar x")
    jarvis.ask("oi")
    session = jarvis.conversation.session_id
    jarvis.memory.activate_session = broken
    jarvis.memory.forget_and_activate_session = broken
    assert "banco" in jarvis.run_command(command)
    assert (jarvis.conversation.session_id, len(jarvis.conversation)) == (session, 2)
    assert jarvis.memory.list_memories() == [(1, "x")]


@pytest.mark.parametrize("limit", [1, 3, 5])
def test_historico_restaurado_tem_pares(tmp_path, limit):
    path = tmp_path / "h.db"
    first = make(path)
    for i in range(4):
        first.ask(f"m{i}")
    roles = [m["role"] for m in make(path, history_limit=limit).conversation.context_with("z")]
    assert roles == ["user", "assistant"] * (len(roles) // 2) + ["user"]
    assert len(roles) >= 3


def test_aviso_de_memoria_fica_fora_do_historico():
    jarvis = make()
    assert "/confirmar" in jarvis.ask("Estou estudando Python")
    assert "/confirmar" not in jarvis.conversation.context_with("x")[1]["content"]
    assert jarvis.memory.list_memories() == []


def test_historico_cabe_no_contexto():
    conversation = Conversation()
    for i in range(5):
        conversation.add_exchange("u" * 100, "a" * 100)
    context = conversation.context_with("nova", max_chars=450)
    assert len(context) == 5 and context[-1]["content"] == "nova"


def test_memorias_sem_palavra_em_comum_e_limite_de_texto():
    memory = MemoryManager(Database(":memory:"))
    memory.remember("Meu nome é Alex")
    assert memory.facts_for_prompt("O que você sabe de mim?") == ["Meu nome é Alex"]
    for i in range(10):
        memory.remember(f"{i} " + "x" * 900)
    assert sum(map(len, memory.facts_for_prompt("nada"))) <= MAX_PROMPT_CHARS


def test_gravacao_concorrente_nao_duplica(tmp_path):
    memory = MemoryManager(Database(tmp_path / "c.db"))
    threads = [threading.Thread(target=memory.remember, args=("mesma coisa",)) for _ in range(20)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(memory.list_memories()) == 1


@pytest.mark.parametrize("payload", [
    [], "x", None, {"message": "x"}, {"message": {"content": 5}},
    {"message": {"content": None}}, {"error": "falhou"},
    {"message": {"content": "a"}, "done": False},
    {"message": {"content": ""}, "done_reason": "length"}])
def test_respostas_malformadas_do_ollama(payload):
    with pytest.raises(AIError):
        OllamaProvider(Settings())._parse(payload)


def load(monkeypatch, **env):
    monkeypatch.setattr(config, "load_dotenv", lambda *a, **k: None)
    for name in list(config.os.environ):
        if name.startswith(("JARVIS_", "ANTHROPIC_")):
            monkeypatch.delenv(name)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    return load_settings()


def test_padrao_sem_chave_e_sem_hardware(monkeypatch):
    settings = load(monkeypatch)
    assert (settings.provider, settings.ollama_model, settings.ollama_num_ctx,
            settings.ollama_num_predict, settings.hardware) == (
        "ollama", "qwen2.5:3b", 4096, 1024, "off")


@pytest.mark.parametrize("env", [
    {"JARVIS_HARDWARE": "bluetooth"},
    {"JARVIS_HARDWARE": "wifi"},
    {"JARVIS_HARDWARE": "wifi", "JARVIS_WIFI_HOST": "192.168.0.9", "JARVIS_DEVICE_TOKEN": "curto"},
    {"JARVIS_OLLAMA_URL": "file:///etc/passwd"}])
def test_configuracao_de_hardware_invalida(monkeypatch, env):
    with pytest.raises(ConfigError):
        load(monkeypatch, **env)


def test_token_nao_aparece_no_repr():
    assert "segredo" not in repr(Settings(device_token="segredo"))
