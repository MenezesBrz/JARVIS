# Phase I — Complete Intelligence Audit (J.A.R.V.I.S. 3.3)

**Data:** 28/12/2026  
**Backup pré-3.3:** `jarvis_code_pre_3_3_20261228_195733.zip` (`206` arquivos, `358.164` bytes, `testzip()=None`, SHA-256 `3cb8b4c5c9b1e2492033ef12a2921567cc199f7b668efea07b752c4a795a21fb`)

## Fluxo completo auditado

```text
Mensagem do usuário
  → Assistant.ask()
      → core/deterministic.py (aritmética AST, % e relógio local)
      → MemoryManager.facts_for_prompt() (SQLite memórias pessoais)
      → LocalKnowledgeBase.search_hits() (SQLite FTS5/BM25)
      → ResearchOrchestrator (se live_web/hybrid e JARVIS_WEB_ENABLED=true)
      → build_system_prompt() (identidade, regras, capacidades, evidências [1..n])
      → Conversation.context_with() (orçamento num_ctx - num_predict - overhead)
      → OllamaProvider (qwen2.5:3b)
      → associate_and_cite() (Citation Engine 3.2 → [n] + unsupported_claims + Fontes:)
      → MemoryManager.save_exchange() → SQLite
      → desktop/main_window.py (renderização no AI Chat)
```

## Problemas reais encontrados na auditoria
1. **CRÍTICO — Renderização plana e sem escape HTML no Desktop (`desktop/main_window.py`):**
   - `self.chat_view.append(f"<b>JARVIS:</b> {reply}")` jogava Markdown cru dentro de `QTextEdit` HTML — **colapsando quebras de linha, títulos, listas, tabelas e blocos de código** em um único bloco de texto sem formatação, além de **não escapar** tags HTML cruas da entrada/resposta.
2. **ALTO — Recuperação RAG permissiva (`core/knowledge.py`):**
   - Um único termo técnico com boost (ex.: `"esp32"` → `2 + 2 = 4.0`) passava no corte `score >= 4.0`, injetando tabelas de pinout em perguntas criativas/gerais (ex.: *"me dê 5 ideias de projetos com ESP32"*).
3. **ALTO — Sem Adaptive Presentation Engine (`core/system_prompt.py`):**
   - O modelo recebia regras genéricas de estilo sem classificação de intenção de apresentação (`conversational`, `comparative`, `code`, `troubleshooting`, `procedural`, etc.).
4. **MÉDIO — Limiar de citação (`web_intelligence/citations/engine.py`):**
   - Precisa evitar associar uma fonte apenas por termos genéricos compartilhados; deve preservar `provenance` e distinguir claramente conhecimento interno, web e geral.
