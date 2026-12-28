# Decisões de Engenharia (ADR)

Registro conciso das principais decisões arquiteturais e seus trade-offs.

## ADR-001: Manter arquitetura independente em Python puro (sem LangChain/AutoGen/CrewAI)
- **Contexto:** o projeto precisa ser compreensível, previsível e mantido por um único desenvolvedor aprendendo engenharia de software e sistemas embarcados.
- **Decisão:** integração direta com Ollama via `urllib` da biblioteca padrão.
- **Trade-off:** menos recursos "prontos" de ecossistemas externos, mas zero bloat de dependências, total controle sobre segurança, orçamento de contexto e diagnóstico.

## ADR-002: Validar credenciais apenas do provedor selecionado
- **Contexto:** anteriormente `ANTHROPIC_API_KEY` era validada mesmo com `JARVIS_PROVIDER=ollama`.
- **Decisão:** validar `ANTHROPIC_API_KEY` exclusivamente quando `provider == "anthropic"`.
- **Trade-off:** nenhum; elimina bloqueio indevido em instalações locais.

## ADR-003: Streaming NDJSON seguro com descarte em caso de erro
- **Contexto:** respostas locais longas podem parecer travadas sem feedback incremental.
- **Decisão:** implementar `generate_stream()` opcional (`JARVIS_OLLAMA_STREAM=true`), verificando o evento final `done: true` e `cancel_event`.
- **Trade-off:** padrão permanece `stream=false` para preservar compatibilidade com renderização Markdown completa e testes existentes; em streaming, o texto aparece em tempo real, mas falhas no meio não gravam resposta parcial no banco nem na RAM.

## ADR-004: SQLite com WAL, migrações versionadas e transações atômicas
- **Contexto:** `/esquecer` antes executava duas operações separadas (`activate_session` e `delete_memory`).
- **Decisão:** adicionar tabela `schema_migrations`, migração v2 (`importance`, `source`), `PRAGMA journal_mode=WAL`, `PRAGMA busy_timeout=5000`, `backup_to()` online e `delete_memory_and_set_session()` em uma única transação.
- **Trade-off:** arquivos auxiliares `-wal`/`-shm` em disco (já adicionados ao `.gitignore`), compensados por melhor concorrência e atomicidade real.

## ADR-005: Protocolo JSON Lines v1 compartilhado (USB e TCP)
- **Contexto:** manter um único protocolo para serial e Wi-Fi simplifica testes e firmware.
- **Decisão:** mensagens JSON `<= 1024` bytes com `protocol_version: 1`, `message_id`, `reply_to`, validação estrita e novo comando opcional `system.status`.
- **Trade-off:** TCP puro com HMAC-SHA256 autentica, mas **não criptografa** o tráfego (ver [SECURITY.md](SECURITY.md)).

## ADR-006: Registro de ações com 3 níveis de permissão (`READ`/`CONTROL`/`SENSITIVE`)
- **Contexto:** preparar futura chamada de ferramentas pela IA sem permitir execução irrestrita.
- **Decisão:** evoluir `ActionRegistry` com `PermissionLevel`, `ActionParam`, `dedup_window_s`, `audit_log()`, `to_json_schema()` e `validate_ai_call()`. A IA permanece bloqueada de acionar ferramentas sem confirmação explícita.
- **Trade-off:** pequena complexidade adicional no registro, grande ganho de segurança e auditabilidade.

## ADR-007: Firmware modularizado em `jarvis_protocol.h` + `esp_hardware.h` + `main.cpp`
- **Contexto:** `main.cpp` concentrava drivers, inicialização, protocolo e rede.
- **Decisão:** extrair `EspHardware` para `include/esp_hardware.h`, adicionar `system.status` e rastreamento de erros de inicialização sem introduzir complexidade de FreeRTOS.
- **Trade-off:** fácil de manter e testar no PC com `harness.cpp`; ainda pendente recompilação em ambiente com PlatformIO/g++.
