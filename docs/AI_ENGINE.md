# Motor de IA

## Provedores (`core/ai_engine.py`)

Todos implementam a interface `AIProvider`:

| Provedor | `JARVIS_PROVIDER` | Dependência extra | Streaming | Saída estruturada |
|---|---|---|---|---|
| `OllamaProvider` | `ollama` (padrão) | nenhuma (stdlib) | sim (NDJSON) | sim (`format: "json"` + validação) |
| `SimulatedProvider` | `simulado` | nenhuma | não (fallback) | não |
| `AnthropicProvider` | `anthropic` | `requirements-anthropic.txt` | não (fallback) | validação local de JSON |

`ProviderCapabilities` informa explicitamente o que cada provedor suporta; `tool_calling` inicia `False` até validação real por modelo.

## Integração direta com Ollama

- Normaliza tanto `http://localhost:11434` quanto `http://localhost:11434/api/chat`.
- Desabilita proxy do sistema (`ProxyHandler({})`) para evitar interferência em tráfego local.
- Rejeita URLs com credenciais embutidas, esquema não HTTP/HTTPS ou porta inválida.
- Parâmetros configuráveis via `.env`:
  - `JARVIS_OLLAMA_MODEL` (padrão `qwen2.5:3b`)
  - `JARVIS_OLLAMA_NUM_CTX` (padrão `4096`)
  - `JARVIS_OLLAMA_NUM_PREDICT` (padrão `1024`, deve ser `< num_ctx`)
  - `JARVIS_OLLAMA_TEMPERATURE` (opcional, `0.0` a `2.0`)
  - `JARVIS_OLLAMA_TOP_P` (opcional, `0.0` a `1.0`)
  - `JARVIS_OLLAMA_REPEAT_PENALTY` (opcional, `0.5` a `2.0`)
  - `JARVIS_OLLAMA_STREAM` (padrão `false`)
  - `JARVIS_TIMEOUT` (padrão `180.0` s, aceita decimais)

## Diagnósticos de erro

O `OllamaProvider` distingue:
- HTTP 404 (modelo ausente, sugere `ollama pull <modelo>`);
- HTTP 400 com mensagem de contexto (`context length` / `num_ctx`);
- Outros erros HTTP (lê corpo JSON limitado a 2 KB);
- Timeout (`JARVIS_TIMEOUT`);
- Servidor indisponível / falha de conexão;
- JSON inválido ou chunk NDJSON malformado;
- Stream interrompido sem `done: true`;
- Cancelamento explícito (`AICancelledError`);
- Resposta vazia ou cortada por `done_reason == "length"`.

Não há retry automático cego em geração de texto para evitar carga duplicada de CPU/GPU em modelos locais lentos.

## Gerenciamento de modelos (`core/model_manager.py`)

- `check_readiness(active_model)`: consulta `/api/version` e `/api/tags`, mede latência e verifica se o modelo configurado está instalado.
- `list_models()`: retorna nome, tamanho em bytes, família, parâmetros e quantização.
- `get_model_info(model)`: consulta `/api/show` para metadados, `capabilities` declaradas e `context_length` quando exposto pelo Ollama.
- Acessível via comando `/modelos` e integrado ao `/status`.

## Engenharia de contexto e prompt

- `core/conversation.py` mantém apenas pares completos (`user` + `assistant`), aplica limite de mensagens e corta trocas mais antigas para caber no orçamento (mantendo sempre a última troca).
- `Assistant._history_budget()` reserva `num_predict` e uma margem fixa de `128` tokens (`PROMPT_OVERHEAD_TOKENS`) para overhead de template do modelo.
- `core/system_prompt.py` declara capacidades reais dinamicamente e diferencia explicitamente ação solicitada, proposta, autorizada, executada e verificada.

## Chamada de ferramentas controlada

`ActionRegistry` (`tools/registry.py`) exporta esquemas JSON (`to_json_schema()`) e valida propostas (`validate_ai_call()`). **Nenhuma** chamada de ferramenta disparada pela IA está ligada ao chat neste momento: a camada existe pronta e testada para habilitação controlada futura.
