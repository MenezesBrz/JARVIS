# J.A.R.V.I.S. — Phase 8 Acceptance Report

**Veredito final:** **`ACCEPTANCE PASSED WITH LIMITATIONS`**

## Critérios de aceitação

| Área | Status | Evidência principal |
|---|---|---|
| Desktop ↔ Core | **PASS** | Chat assíncrono, GUI responsiva (`9 ticks`), erro seguro, confirmação/recusa de ações e shutdown limpo verificados |
| Core ↔ Ollama (**real**) | **PASS** | `qwen2.5:3b` (`v0.40.26`): `/status`, `/modelos`, `ask`, streaming, cancelamento sem corromper DB, reload e erros verificados |
| Core ↔ Tool Orchestrator | **PASS (c/ observação menor)** | Permissões `READ`/`CONTROL`/`SENSITIVE`, validação de schema e dedup OK; rejeições em `validate_ai_call()` ainda não gravam entrada em `audit_log()` |
| Desktop ↔ Hardware Bridge (**simulado**) | **PASS** | TCP HMAC inválido recusado, conexão, `HardwareRegistry`, temperatura simulada, reconexão e shutdown limpo verificados |
| Voice ↔ AI (**mockado**) | **PASS (simulado)** | Ciclo push-to-talk, erros STT/TTS, cancelamento e `persist_audio=False` verificados |
| Desktop Packaging (`.exe`) | **PASS** | `JARVISCommandCenter.exe` presente com DLLs Qt6 e inicialização limpa confirmada |
| Segurança | **PASS (c/ limitações conhecidas)** | Sem execução arbitrária, `resolve_local()` bloqueando `8.8.8.8`/`0.0.0.0`/`224.0.0.1`, redação de segredos em logs, `pip-audit` limpo |
| Hardware físico / Voz real / Host C++ | **PENDENTE (LIMITAÇÃO)** | ESP32 e periféricos aguardando entrega; sem backends de áudio; sem `g++` no Windows |

## Achados de segurança e limitações explícitas

1. **Wi-Fi TCP sem TLS (limitação conhecida):** a autenticação `HMAC-SHA256` protege contra acesso não autorizado e replay de nonce, mas **não fornece criptografia de confidencialidade nem autentica a placa**. Nunca exponha a porta `8765` à internet nem use para cargas perigosas.
2. **Dados em disco sem criptografia:** `data/`, `.env`, backups e `secrets.h` permanecem sem criptografia em repouso.
3. **Auditoria de propostas rejeitadas:** `validate_ai_call()` bloqueia propostas inválidas/desconhecidas, mas ainda não registra essas rejeições no `audit_log()` (melhoria recomendada).
4. **Thread daemon no shutdown imediato:** após `stop_core()`, uma thread daemon de refresh de status/modelos pode levar até 3 s para encerrar caso o Ollama esteja em consulta.
5. **Testes físicos não executados:** nenhuma placa ESP32, sensor, display, buzzer, microfone ou alto-falante físico foi testado.

## Próximos passos exatos antes da integração física da ESP32

1. Aguardar a entrega da **ESP32 DevKitC-32 (CH340C)** e confirmar visualmente o modelo de cada sensor (especialmente temperatura e OLED).
2. Instalar o driver **WCH CH340** no Windows 11 (se necessário) e conferir a porta `COMx` com cabo USB de dados.
3. (Opcional) Instalar `g++` (MSYS2/MinGW-w64) para executar os 5 testes de `tests/test_firmware_host.py`.
4. Configurar os pinos reais verificados em `firmware/esp32/include/config.h` (atualmente todos em `-1`).
5. Gravar o firmware via PlatformIO (`pio run -d firmware\esp32 -t upload`) e validar primeiro apenas `system.hello`/`system.ping`/`system.status` por USB antes de conectar qualquer sensor.
6. Testar `psa_mac_compute` (HMAC-SHA256) na ESP32 real caso habilite o modo Wi-Fi em rede local isolada.
