"""Testes sem internet e sem chave de API."""
import logging
from types import SimpleNamespace

import anthropic
import pytest

from config import ConfigError, Settings
from core.ai_engine import AIError, AnthropicProvider, SimulatedProvider
from core.assistant import Assistant
from core.conversation import Conversation
from memory.database import Database
from memory.memory_manager import MemoryManager


def make_assistant(provider=None, path=":memory:"):
    return Assistant(Settings(), provider or SimulatedProvider(),
                     MemoryManager(Database(path)), logging.getLogger("teste"))


def fake_client(response=None, error=None):
    def create(**kwargs):
        if error:
            raise error
        return response
    return SimpleNamespace(messages=SimpleNamespace(create=create))


def response(*blocks, stop="end_turn"):
    content = [SimpleNamespace(type=t, text=x) for t, x in blocks]
    return SimpleNamespace(content=content, stop_reason=stop)


def test_mantem_contexto():
    jarvis = make_assistant()
    jarvis.ask("primeira")
    assert "Mensagem 2" in jarvis.ask("segunda")


def test_limite_de_historico_comeca_pelo_usuario():
    conv = Conversation(limit=4)
    for i in range(5):
        conv.add_exchange(f"u{i}", f"a{i}")
    context = conv.context_with("nova")
    assert len(context) == 5 and context[0] == {"role": "user", "content": "u3"}


def test_memoria_persiste(tmp_path):
    path = tmp_path / "t.db"
    make_assistant(path=path).run_command("/lembrar gosto de Python")
    assert make_assistant(path=path).memory.facts_for_prompt() == ["gosto de Python"]


def test_esquecer_e_sair():
    jarvis = make_assistant()
    jarvis.run_command("/lembrar x")
    assert "apagada" in jarvis.run_command("/esquecer 1")
    assert jarvis.memory.list_memories() == []
    jarvis.run_command("sair")
    assert jarvis.should_exit


def test_ignora_blocos_de_raciocinio():
    client = fake_client(response(("thinking", ""), ("text", "Olá")))
    provider = AnthropicProvider(Settings(), client=client)
    assert provider.generate("s", [{"role": "user", "content": "oi"}]) == "Olá"


def test_erro_de_conexao_nao_altera_historico():
    error = anthropic.APIConnectionError(request=SimpleNamespace())
    jarvis = make_assistant(AnthropicProvider(Settings(), client=fake_client(error=error)))
    with pytest.raises(AIError, match="conexão"):
        jarvis.ask("oi")
    assert len(jarvis.conversation) == 0


def test_resposta_vazia():
    provider = AnthropicProvider(Settings(), client=fake_client(response()))
    with pytest.raises(AIError, match="vazia"):
        provider.generate("s", [{"role": "user", "content": "oi"}])


def test_sem_chave():
    with pytest.raises(ConfigError):
        AnthropicProvider(Settings(api_key=""))
