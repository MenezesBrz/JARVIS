# Phase 5 — Hybrid Intelligence Validation (J.A.R.V.I.S. 3.1)

**Data:** 28/12/2026  
**Estado:** **`SOFTWARE VERIFIED`** (offline, determinístico e roteamento híbrido)

## Estratégia de classificação (`classify_route()` + `core/deterministic.py`)
| Categoria de pergunta | Modo `web_enabled=False` | Modo `web_enabled=True` | Comportamento |
|---|---|---|---|
| Aritmética / porcentagem / relógio local | `deterministic` | `deterministic` | Resolvido sem LLM via AST seguro (`core/deterministic.py`) |
| Projeto JARVIS / ESP32 / `/status` | `local_rag` | `local_rag` | Consulta apenas SQLite FTS5 local (sem vazar contexto local à web) |
| Pergunta temporal / versão atual / CVE | `local_rag` | `live_web` | Quando offline, nunca finge ter buscado na internet |
| Comparação local + atual (ex.: firmware + CVE) | `local_rag` | `hybrid` | Combina evidência local e web com numeração única `[1..n]` |
| Entrada vazia | `insufficient` | `insufficient` | Não dispara busca nem inferência desnecessária |

## Privacidade
- Conteúdo da memória pessoal (`MemoryManager`) e documentos locais (`category='personal'`) **não** são enviados a provedores de busca web.
- Quando `JARVIS_WEB_ENABLED=false` (padrão), nenhuma consulta sai da máquina.
