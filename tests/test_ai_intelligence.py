"""Testes da melhoria de inteligência local: RAG em docs/, parâmetros calibrados e limpeza <think>."""
import json
import logging

from config import Settings
from core.ai_engine import OllamaProvider, SimulatedProvider, _clean_model_text
from core.assistant import Assistant
from core.knowledge import LocalKnowledgeBase
from memory.database import Database
from memory.memory_manager import MemoryManager


def test_local_knowledge_base_recupera_fatos_reais(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "HARDWARE_COMPATIBILITY.md").write_text(
        "# Compatibilidade\nOs pinos da ESP32 trabalham em 3,3 V e não toleram 5 V.\n",
        encoding="utf-8",
    )
    kb = LocalKnowledgeBase(tmp_path)
    hits = kb.search("Posso ligar sensor de 5V direto no pino GPIO da ESP32?")
    assert len(hits) == 1
    assert "3,3 V" in hits[0]
    assert kb.search("Qual a cor do céu hoje?") == []


def test_clean_think_blocks_e_parametros_calibrados():
    assert _clean_model_text("<think>raciocinio interno</think>\nResposta final.") == "Resposta final."

    s = Settings(ollama_model="qwen3.5:2b")
    assert s.ollama_temperature == 0.25
    assert s.ollama_top_p == 0.85
    assert s.ollama_repeat_penalty == 1.12
    assert s.ollama_think is False

    prov = OllamaProvider(s)
    payload = prov._build_payload("sys", [{"role": "user", "content": "oi"}])
    assert payload["think"] is False
    assert payload["options"]["temperature"] == 0.25
    assert payload["options"]["top_p"] == 0.85
    assert payload["options"]["repeat_penalty"] == 1.12


def test_assistant_injeta_conhecimento_no_prompt():
    seen = []
    prov = SimulatedProvider()
    prov.generate = lambda system, messages: seen.append(system) or "ok"
    jarvis = Assistant(
        Settings(provider="simulado"),
        prov,
        MemoryManager(Database(":memory:")),
        logging.getLogger("test_kb"),
    )
    jarvis.ask("Posso ligar 5V no GPIO da ESP32?")
    assert "CONHECIMENTO VERIFICADO DO PROJETO JARVIS" in seen[-1]
    assert "3,3 V" in seen[-1] or "3.3 V" in seen[-1]
