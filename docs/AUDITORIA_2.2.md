# Auditoria Técnica — J.A.R.V.I.S. 2.2

**Data:** 28/12/2026  
**Branch / Commit base:** `main` @ `7550f85` (com alterações locais preservadas)  
**Ambiente:** Windows 11, AMD Ryzen 5 5600GT (6C/12T), 7,4 GB RAM, Python `3.15.0` (`.venv`), SQLite `3.53.4` (**FTS5 disponível**), Ollama `0.40.26`.

## Descoberta Cockpit / MegaBrain
- Não foram encontrados arquivos, pastas, skills, regras, workflows ou MCPs chamados `Cockpit` ou `MegaBrain` no workspace `c:\Users\Pichau\Desktop\JARVIS` nem em `%USERPROFILE%\.gemini\antigravity`.
- Apenas as skills embutidas do ambiente Antigravity estão disponíveis (sem customizações locais de projeto).
- Execução realizada sequencialmente neste agente único (revisão de código, benchmark, implementação e testes).

## Preservação e Backups
- **Backup do código (sem `.env`, `.db`, `.venv*`, `dist*`, `build`, `.pio`, `.git`):**
  `C:\Users\Pichau\.gemini\antigravity\brain\8a2a76cb-e1b5-425c-8fff-b478873f2ca5\scratch\backups\jarvis_code_pre_2_2_20261228_142045.zip` (123 arquivos, `178680` bytes, `testzip=None`, SHA-256 `4b50dda9d2537c89fce271089b1c7e9f54b7497bc94c86280b74088063f285f1`).
- **Diff Git pré-2.2:** `git_diff_pre_2_2_20261228_142045.patch` (na mesma pasta).
- **Backup SQLite consistente (`%LOCALAPPDATA%\JARVIS\jarvis.db`, via `Connection.backup()` em modo read-only):**
  `localappdata_jarvis_db_20261228_142140.db` (`36864` bytes, `PRAGMA quick_check = ('ok',)`, `0` memórias, `8` mensagens).
- **Pasta `data/` do repositório:** contém apenas `.gitkeep` (nenhum banco local no repo).

## Inventário resumido
- **Core (`core/`):** `ai_engine.py`, `assistant.py`, `conversation.py`, `knowledge.py`, `memory_analyzer.py`, `model_manager.py`, `system_prompt.py`, `tool_orchestrator.py`.
- **Memória (`memory/`):** `database.py`, `memory_manager.py`, `memory_suggestions.py`.
- **Ferramentas (`tools/`):** `registry.py`, `hardware_actions.py`.
- **Hardware (`hardware/`):** `config.py`, `peripherals.py`, `registry.py`, `service.py`, `communication/{connection_manager,message,protocol,serial_manager,transport,wifi_manager}.py`, `devices/{buzzer,display}.py`, `sensors/{presence,temperature}.py`.
- **API / Voz / Desktop:** `api/server.py`, `voice/pipeline.py`, `desktop/{app,controller,main_window,theme}.py`.
- **Firmware (`firmware/esp32/`):** `platformio.ini`, `include/{config,esp_hardware,jarvis_protocol,ld2410,secrets.example}.h`, `src/main.cpp`, `test_host/harness.cpp`.
- **Testes (`tests/`):** 20 arquivos de teste + `fake_esp32.py`.
- **Docs (`docs/`):** 26 documentos Markdown + relatórios na raiz.

## Achados da auditoria

| ID | Severidade | Arquivo / Linha | Evidência (tipo) | Impacto | Correção proposta | Status |
|---|---|---|---|---|---|---|
| **A-01** | **Alto** | `core/knowledge.py:86-102` | Inspeção estática + reproduzido em teste | `LocalKnowledgeBase` carrega tudo em memória a cada instância, sem persistência, sem SQLite FTS5/BM25, sem metadados (hash, categoria, posição, versão), sem indexação incremental e sem comando de gerenciamento/remoção. | Evoluir para `KnowledgeEngine` sobre SQLite **FTS5** com hash incremental, transações, categorias (`personal` opt-in), preservação de blocos de código e comandos `/conhecimento`. | A corrigir na Fase 3 |
| **A-02** | **Alto** | `core/knowledge.py:42-83` | Inspeção estática | Chunking ignora estrutura de blocos de código (remove apenas linhas ```` ``` ````) e pode cortar trechos no meio de código/explicações; também não protege explicitamente contra conteúdo com instruções de prompt injection dentro de documentos. | Preservar blocos de código inteiros, registrar `chunk_index`/posição/hash e sanitizar/delimitar conteúdo recuperado como dado não confiável com aviso explícito anti-injection. | A corrigir na Fase 3 |
| **A-03** | **Alto** | `core/assistant.py:160-210` | Inspeção estática | Não há roteamento determinístico para cálculos matemáticos, data/hora local ou conversões simples; modelos 2B–3B frequentemente erram aritmética e inventam valores. | Adicionar roteador determinístico seguro (AST sem `eval()` para aritmética, data/hora do sistema) e orçamento explícito de contexto (`ContextBudget`) evitando truncamento silencioso. | A corrigir na Fase 4 |
| **A-04** | **Médio** | `core/ai_engine.py:400-560` | Inspeção estática | `OllamaProvider` descarta métricas reais retornadas pela API (`eval_count`, `eval_duration`, `prompt_eval_count`, `prompt_eval_duration`, `load_duration`) e não mede TTFT nem envia `keep_alive` configurável. | Registrar `InferenceMetrics` em `last_metrics` (TTFT no streaming, latência total, `eval_count`, `tok/s` medido apenas quando `eval_duration > 0`, parâmetros efetivamente enviados) e expor `keep_alive` opcional. | A corrigir na Fase 4 |
| **A-05** | **Médio** | `core/ai_engine.py:465-470` | Inspeção estática | No streaming (`on_token`), chunks com `<think>...</think>` são emitidos crus ao callback antes de `_clean_model_text` limpar o texto final. | Adicionar filtro de estado para tags `<think>` durante streaming ou suprimir emissão dentro de bloco `<think>`. | A corrigir na Fase 4 |
| **A-06** | **Médio** | `desktop/main_window.py:46-55` | Inspeção estática | Command Center não exibe métricas reais de inferência (latência, mediana/p95, TTFT, tok/s), estado do Knowledge Engine (documentos/chunks/categorias/última indexação) nem último resultado de Benchmark. | Adicionar abas/painéis *Knowledge* e *Benchmark* e cartões de métricas reais (exibindo `"Sem dados"` quando não há medição). | A corrigir na Fase 5 |
| **A-07** | **Médio** | `hardware/communication/wifi_manager.py` / `api/server.py` | Inspeção estática (limitação conhecida) | Wi-Fi TCP autentica com `HMAC-SHA256` (nonce único), mas **não possui TLS**; Mobile API HTTP local também não possui TLS embutido. | Manter bloqueio de exposição pública, documentar deployment em loopback/VPN/proxy TLS e não criar criptografia caseira. | Documentado / Mitigado |
| **A-08** | **Baixo** | `core/assistant.py:175-182` | Reproduzido na Fase 3 | Quando `AICancelledError` é lançada, `Assistant.ask()` loga `Falha na IA: causa=NoneType` em nível `ERROR` (pois `AICancelledError` herda de `AIError`). | Logar `AICancelledError` em `INFO` em vez de `ERROR`. | A corrigir na Fase 4 |
| **A-09** | **Baixo** | `core/ai_engine.py:21` / `core/knowledge.py:111` | Inspeção estática | Em `core/knowledge.py`, `_extra_tokens()` adiciona `3v3`/`5v`, mas documentos que falam em `3,3V` sem espaço não acionam o match. | Cobrir `"3,3v"` / `"3.3v"` / `"3,3 v"` / `"3.3 v"` / `"3v3"` e `"5v"` / `"5 v"`. | A corrigir na Fase 3 |
| **A-10** | **Baixo** | `tests/test_firmware_host.py` | Reproduzido (Fase 3/3.1) | 5 testes C++ de host ficam pulados por ausência de `g++` no Windows. | Manter explicitamente documentado como `SKIPPED` (não requer alteração de código). | Limitação de ambiente |
