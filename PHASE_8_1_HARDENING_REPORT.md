# J.A.R.V.I.S. — Phase 8.1: Security & Reliability Hardening Report

**Status:** **`COMPLETED`**

## Alterações implementadas

1. **Auditoria de propostas rejeitadas ([tools/registry.py](file:///c:/Users/Pichau/Desktop/JARVIS/tools/registry.py), [core/tool_orchestrator.py](file:///c:/Users/Pichau/Desktop/JARVIS/core/tool_orchestrator.py))**
   - `validate_ai_call()` agora registra no `audit_log()` todas as rejeições antes da execução, com status explícitos: `rejected_schema`, `rejected_unknown_tool` e `rejected_params` (sem gravar valores sensíveis dos argumentos).
   - Adicionado `record_decision()` para auditar recusas humanas explícitas (`rejected_by_user`) em `ToolOrchestrator.reject()` sem duplicar registros.
2. **Shutdown determinístico ([desktop/controller.py](file:///c:/Users/Pichau/Desktop/JARVIS/desktop/controller.py))**
   - Adicionados `_stop_event` e rastreamento de threads em `_workers` (`_spawn_worker()`).
   - `stop_core(join_timeout_s=0.5)` sinaliza parada, cancela geração ativa, faz `join()` limitado das threads de trabalho, encerra hardware/banco e descarta sinais tardios. Repetir `stop_core()` é idempotente.
3. **Documentação de segurança de rede**
   - Mantida e reafirmada a limitação: Wi-Fi TCP autentica via `HMAC-SHA256` (nonce único por conexão, proteção contra replay de nonce), mas **não possui TLS** e não autentica criptograficamente a placa.

## Testes executados
- [tests/test_phase8_1_9.py](file:///c:/Users/Pichau/Desktop/JARVIS/tests/test_phase8_1_9.py): validou exatamente a sequência `['rejected_schema', 'rejected_schema', 'rejected_unknown_tool', 'rejected_params', 'executed', 'rejected_by_user']`.
- [tests/test_desktop.py](file:///c:/Users/Pichau/Desktop/JARVIS/tests/test_desktop.py): validou shutdown repetido idempotente (`1 passed in 2.11s`).
- Suíte completa `.venv`: **`186 passed, 6 skipped in 16.51s`** (antes: `184 passed, 6 skipped`).
- `pip check`: OK • `pip-audit`: **`No known vulnerabilities found`**.
