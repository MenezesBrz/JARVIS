# J.A.R.V.I.S. — Phase 10: Advanced System Validation Report

**Status:** **`SOFTWARE VALIDATED WITH DOCUMENTED LIMITATIONS`**

## Matriz de integração

| Fluxo | Tipo de validação | Resultado |
|---|---|---|
| A. Desktop → Core → Ollama | Simulado (GUI) + Real (`qwen2.5:3b` na Fase 8) | **PASS** (chat, streaming `3.71s`, cancelamento, erro seguro, GUI responsiva) |
| B. Core → Memory → SQLite | Automatizado + isolado | **PASS** (migração v1→v2, WAL, transação atômica, backup online, integridade `ok`) |
| C. Core → Tool Orchestrator | Automatizado | **PASS** (`READ`/`CONTROL`/`SENSITIVE`, schema, dedup, auditoria de rejeições) |
| D. Core → Hardware Bridge → ESP32 | Simulado (`SimulatedESP32`) | **PASS** (HMAC, desconexão/reconexão, `HardwareRegistry`, `stop()` limpo) |
| E. Voice → Core → Ollama → Voice | Mockado (sem microfone/speaker) | **PASS** (push-to-talk, erros STT/TTS, cancelamento, `persist_audio=False`) |
| F. Desktop executable (`.exe`) | Smoke test local Windows 11 | **PASS** (reconstruído após hardening da Fase 8.1) |

## Confiabilidade, segurança e dependências
- `pip check`: `No broken requirements found.`
- `pip-audit`: **`No known vulnerabilities found`**
- Sem `g++` no Windows: os **5 testes C++ de host** (`tests/test_firmware_host.py`) permanecem explicitamente **SKIPPED** (com `ArduinoJson.h` v7.4.3 já presente em `firmware/esp32/.pio/libdeps/`).

## Métricas observadas (condições reais desta máquina Windows 11)
- Inferência Ollama `qwen2.5:3b` (Fase 8): `24.81s` na primeira chamada (inclui carregamento em memória); `3.71s` em streaming subsequente (`9` chunks).
- `/status` contra `localhost`: `~4.1s` (resolução IPv6 `::1` antes de IPv4 `127.0.0.1` no Windows; usar `http://127.0.0.1:11434/api/chat` reduz a espera).
- Suíte completa `.venv`: `186 passed, 6 skipped in 16.51s`.
- Teste GUI `.venv-desktop`: `1 passed in 2.11s`.
