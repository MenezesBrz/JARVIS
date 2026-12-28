# Firmware ESP32

Firmware modular em C++17 / Arduino / PlatformIO localizado em `firmware/esp32/` (versão `0.2.0`).

**Status de verificação:**
- A versão `0.1.0` foi compilada anteriormente para `esp32dev` via `arduino-cli` (ver [AUDITORIA.md](AUDITORIA.md)).
- A versão modularizada `0.2.0` **não foi compilada nesta revisão** porque `g++`, `arduino-cli` e `PlatformIO` não estão instalados neste ambiente.
- **Nunca foi executada em placa ESP32 física.**

## Organização dos arquivos

| Arquivo | Responsabilidade |
|---|---|
| `platformio.ini` | Configuração de placa, baud e `ArduinoJson@^7` |
| `include/config.h` | Mapeamento de pinos e sensores (todos `-1` por padrão — nada é acionado sem configuração explícita) |
| `include/secrets.example.h` | Modelo para `secrets.h` (ignorado pelo Git) |
| `include/jarvis_protocol.h` | Parser/validador/despachante do protocolo v1, `system.status`, `FIRMWARE_VERSION`, `LineReader` |
| `include/ld2410.h` | Leitor dos quadros UART (`F4 F3 F2 F1 ... F8 F7 F6 F5`) do sensor HLK-LD2410C |
| `include/esp_hardware.h` | Classe `EspHardware`: inicialização segura, registro de `init_errors`, update não bloqueante e HMAC-SHA256 em tempo constante |
| `src/main.cpp` | Orquestrador fino: Serial, Wi-Fi TCP com sub-rede restrita, eventos periódicos e `setup()`/`loop()` |
| `test_host/harness.cpp` | Harness de teste do protocolo no PC (Hardware simulado) |

## Mudanças da versão 0.2.0

1. Separação de `EspHardware` para `include/esp_hardware.h`.
2. Adição do comando `system.status` (`firmware`, `uptime_ms`, `free_heap`, `init_errors`).
3. Validação de configuração na inicialização (ex.: `TEMP_PIN < 0`, `I2C_SDA_PIN`/`I2C_SCL_PIN` inconsistentes, falha no `oled.begin()`) sem travar o restante do firmware.
4. `system.auth` em sessão já autenticada retorna `already_authed` em vez de derrubar a sessão.
5. `LineReader` ignora `\r` (CRLF seguro).
6. Correção de `lastWifiData` ao aceitar novo cliente TCP e proteção contra máscara de sub-rede zero.
7. `jarvis::Protocol` alocado estaticamente (sem `new`).

## Regra importante

A porta `Serial` é exclusiva do protocolo JSON Lines. **Não adicione `Serial.print` de depuração.**
