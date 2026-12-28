# Arquitetura do J.A.R.V.I.S.

Este documento descreve a arquitetura **real e implementada** do repositório.

## Visão geral

O JARVIS é um assistente pessoal independente em Python com separação clara em camadas e sem dependência de frameworks externos de agentes (como LangChain, AutoGen ou CrewAI).

```text
┌──────────────────────────────────────────────────────────┐
│ Interface (main.py — terminal Rich)                      │
└──────────────────────────┬───────────────────────────────┘
                           ▼
┌──────────────────────────────────────────────────────────┐
│ Orquestração (core/assistant.py)                         │
│ - Comandos de usuário  - Orçamento de contexto           │
│ - Filtro de dados sensíveis  - Diagnósticos (/status)    │
└───────┬──────────────────┬───────────────────┬───────────┘
        ▼                  ▼                   ▼
┌───────────────┐  ┌───────────────┐  ┌────────────────────┐
│ Motor de IA   │  │ Memória       │  │ Ferramentas        │
│ core/         │  │ memory/       │  │ tools/             │
│ - ai_engine   │  │ - manager     │  │ - registry         │
│ - model_mgr   │  │ - suggestions │  │ - hardware_actions │
│ - prompt      │  │ - database    │  └─────────┬──────────┘
│ - conversation│  │   (SQLite v2) │            ▼
└───────┬───────┘  └───────────────┘  ┌────────────────────┐
        ▼                             │ Hardware Bridge    │
  Ollama local                        │ hardware/          │
  (ou simulado /                      │ - service          │
   Anthropic opt.)                    │ - sensors/devices  │
                                      │ - communication    │
                                      └─────────┬──────────┘
                                                ▼
                                      ┌────────────────────┐
                                      │ Firmware ESP32     │
                                      │ firmware/esp32/    │
                                      │ (simulado em PC)   │
                                      └────────────────────┘
```

## Separação de responsabilidades

| Camada | Diretório/Arquivo | Responsabilidade |
|---|---|---|
| Interface | `main.py` | Loop de entrada/saída, renderização Markdown/streaming, captura de Ctrl+C |
| Configuração | `config.py` | Leitura e validação tipada de `.env` e variáveis de ambiente |
| Orquestração | `core/assistant.py` | Coordena provedor, contexto, memória, comandos e hardware |
| Motor de IA | `core/ai_engine.py`, `core/model_manager.py` | Abstração `AIProvider`, Ollama HTTP direto, streaming NDJSON, diagnóstico de modelos |
| Contexto e Prompt | `core/conversation.py`, `core/system_prompt.py` | Janela de pares completos, orçamento de caracteres, prompt dinâmico |
| Memória | `memory/` | SQLite v2, migrações, transações atômicas, busca por palavras-chave, sugestões, backup |
| Ferramentas | `tools/` | `ActionRegistry` com `READ`/`CONTROL`/`SENSITIVE`, validação de argumentos, dedup e auditoria |
| Ponte de Hardware | `hardware/` | Transporte USB/TCP, protocolo v1, enquadramento, deduplicação, estado unificado |
| Firmware | `firmware/esp32/` | Protocolo C++17 (`jarvis_protocol.h`), drivers (`esp_hardware.h`), loop (`main.cpp`) |
| Observabilidade | `utils/logger.py` | Log rotativo com filtro de redação de segredos e restrição de permissão POSIX |

## Fronteiras de segurança

1. **IA -> Ferramentas:** o modelo **não executa** código, shell nem comandos de hardware. `ActionRegistry` exige validação de schema e confirmação explícita para origem `"ai"` (exceto ações `READ` explicitamente marcadas com `allow_ai_read=True`).
2. **Python -> ESP32:** apenas comandos tipados do protocolo v1 (`device.action` registrados). Nenhum GPIO arbitrário é aceito.
3. **Rede local (Wi-Fi):** `resolve_local()` recusa IPs públicos, reservados, multicast e `0.0.0.0` em todos os registros DNS retornados. A ESP32 exige `HMAC-SHA256` em sub-rede local.
4. **Provedores:** credenciais da Anthropic só são validadas quando `JARVIS_PROVIDER=anthropic`.

## O que ainda é intencionalmente separado/futuro

- `voice/` e `interface/` (GUI) permanecem vazias até haver implementação real.
- Chamada automática de ferramentas pelo modelo está preparada no `ActionRegistry`, mas **não ativada** no loop de conversa.
