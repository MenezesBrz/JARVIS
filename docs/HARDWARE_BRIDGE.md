# Ponte de Hardware (Python Hardware Bridge)

Camada que isola a inteligência do JARVIS da comunicação física com a ESP32. A IA nunca manipula GPIO diretamente.

**Estado real:** validado apenas com simuladores (`FakeTransport`, `SimulatedESP32`, `FakeSerialPort`). **Não testado com ESP32 física.**

## Estrutura (`hardware/`)

| Módulo | Papel |
|---|---|
| `service.py` | `HardwareService` e `HardwareState` (estado unificado, cache de eventos, `diagnostics()`) |
| `communication/transport.py` | Interface abstrata `Transport` (`open`, `read`, `write`, `close`) |
| `communication/message.py` | Codificação/validação do protocolo v1 (`MAX_MESSAGE_BYTES=1024`, `MAX_JSON_DEPTH=6`) |
| `communication/protocol.py` | `LineBuffer` (remontagem de fragmentos e descarte de linhas gigantes) e `DuplicateFilter` (256 IDs) |
| `communication/connection_manager.py` | Thread de leitura/reconexão, handshake, HMAC, ping/RTT, métricas e despacho thread-safe |
| `communication/serial_manager.py` | Transporte USB/Serial (`pyserial` opcional) e detecção de VIDs ESP32 |
| `communication/wifi_manager.py` | Transporte TCP local com validação de todos os endereços DNS |
| `sensors/temperature.py` | `TemperatureSensor` (valida faixa `-55 °C` a `125 °C`) |
| `sensors/presence.py` | `PresenceSensor` (HLK-LD2410C; valida tipos estritos) |
| `devices/display.py` | `Display` (1–64 caracteres imprimíveis) |
| `devices/buzzer.py` | `Buzzer` (10–2000 ms) |

## Confiabilidade e estado unificado

- `ConnectionManager.status_snapshot()` expõe: `state`, `connected`, `transport`, `device_info`, `last_error`, `reconnect_attempts`, `messages_rx`, `messages_tx`, `protocol_errors`, `duplicates_dropped`, `last_rtt_ms` e `last_rx_age_s`.
- `HardwareService.status()` separa **módulos declarados pela placa conectada** (`declared_modules`) de **módulos ausentes/indisponíveis** (`unavailable_modules`). Um módulo nunca é reportado como operacional apenas por existir na configuração.
- Comandos **não** são reenviados automaticamente em caso de timeout (`HardwareError`), evitando efeitos colaterais duplicados.
- Reconexão usa backoff exponencial limitado (`1 s` até `30 s`).
