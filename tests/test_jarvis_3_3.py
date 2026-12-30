"""Testes da versão J.A.R.V.I.S. 3.3: apresentação adaptativa, Markdown seguro e retrieval."""
import logging

from config import BASE_DIR, Settings
from core.ai_engine import SimulatedProvider
from core.assistant import Assistant
from core.knowledge import LocalKnowledgeBase
from core.markdown_render import markdown_to_safe_html
from core.presentation import classify_presentation
from memory.database import Database
from memory.memory_manager import MemoryManager


def test_presentation_classifier_adapts_to_intent():
    assert classify_presentation("Hello.").kind == "conversational"
    assert classify_presentation("Oi").kind == "conversational"
    assert classify_presentation("Compare USB serial e Wi-Fi").use_table is True
    assert classify_presentation("My ESP32 is not connecting").kind == "troubleshooting"
    assert classify_presentation("Write a Python script to parse JSON").kind == "code"
    assert classify_presentation("Give me 5 ESP32 project ideas").kind == "instructional"
    assert classify_presentation("Como instalar o PlatformIO passo a passo").use_numbered_list is True
    assert classify_presentation("Quem é Max Verstappen?").use_headings is False


def test_markdown_renderer_formats_elements_and_escapes_xss():
    raw = (
        "# Título\n"
        "Texto com **negrito**, *itálico* e `code()`.\n"
        "- item 1\n- item 2\n"
        "1. passo A\n2. passo B\n"
        "> Citação útil\n"
        "| Col1 | Col2 |\n|---|---|\n| A | B |\n"
        "```python\nprint('<script>alert(1)</script>')\n```\n"
        "Veja [Docs](https://docs.python.org/3/).\n"
        "<img src=x onerror=alert(1)>"
    )
    rendered = markdown_to_safe_html(raw)
    assert "<div style=\"font-size:13pt;" in rendered
    assert "<b>negrito</b>" in rendered
    assert "<i>itálico</i>" in rendered
    assert "<code" in rendered and "code()</code>" in rendered
    assert "<ul" in rendered and "<li>item 1</li>" in rendered
    assert "<ol" in rendered and "<li>passo A</li>" in rendered
    assert "<blockquote" in rendered
    assert "<table" in rendered and "<th" in rendered and "<td" in rendered
    assert '<a href="https://docs.python.org/3/"' in rendered
    # XSS deve estar completamente escapado.
    assert "<script>" not in rendered
    assert "<img " not in rendered
    assert "&lt;script&gt;" in rendered
    assert "&lt;img " in rendered


def test_knowledge_retrieval_avoids_irrelevant_pinout_contamination():
    kb = LocalKnowledgeBase(BASE_DIR)
    assert kb.search_hits("Quem é Max Verstappen?") == []
    assert kb.search_hits("Give me five ideas for hobbies") == []


def test_assistant_skips_rag_for_simple_greeting_and_passes_presentation_hint():
    seen = []
    prov = SimulatedProvider()
    prov.generate = lambda system, messages: seen.append(system) or "Olá!"
    jarvis = Assistant(
        Settings(provider="simulado"),
        prov,
        MemoryManager(Database(":memory:")),
        logging.getLogger("test_33"),
    )
    jarvis.ask("Oi")
    assert "CONHECIMENTO VERIFICADO" not in seen[-1]
    assert "SEM títulos" in seen[-1]
