# Especificação do Protocolo JARVIS v1

Especificação compartilhada entre Python (`hardware/communication/message.py`) e firmware ESP32 (`firmware/esp32/include/jarvis_protocol.h`). Veja também o resumo anterior em [PROTOCOLO.md](PROTOCOLO.md).

## Transporte e enquadramento

- **Formato:** JSON Lines (um objeto UTF-8 por linha terminado em `\n`; o firmware também ignora `\r`).
- **Tamanho máximo:** `1024` bytes incluindo `\n`. Linhas maiores são descartadas inteiras até a próxima quebra de linha.
- **Profundidade máxima de JSON:** `6` no Python, `4` no firmware (`DeserializationOption::NestingLimit(4)`).
- **Canais:** USB Serial (`115200` baud) e TCP local (porta `8765`).

## Campos obrigatórios e opcionais

| Campo | Obrigatório | Regra |
|---|---|---|
| `protocol_version` | sim | inteiro `1` (rejeita `bool`) |
| `message_id` | sim | 1–40 chars `[A-Za-z0-9_-]` |
| `type` | sim | `command`, `ack`, `error` ou `event` |
| `source`, `destination` | sim | `jarvis` ou `esp32` |
| `device` | sim | 1–24 chars `[a-z0-9_]` |
| `action` | em `command` | 1–24 chars `[a-z0-9_]` |
| `event` | em `event` | 1–24 chars `[a-z0-9_]` |
| `reply_to` | em `ack`/`error` | mesmo formato de `message_id` |
| `data` | não | objeto JSON (padrão `{}`) |
| `timestamp` | não | inteiro não negativo (reservado) |

No Python, campos desconhecidos e `NaN`/`Infinity` são rejeitados.

## Comandos

| `device.action` | `data` enviado | `data` no `ack` |
|---|---|---|
| `system.auth` | `{"hmac": "<64 hex>"}` | `{}` (somente Wi-Fi) |
| `system.hello` | `{}` | `{"device_id", "firmware", "capabilities"}` |
| `system.ping` | `{}` | `{}` |
| `system.status` | `{}` | `{"device_id", "firmware", "uptime_ms", "free_heap", "init_errors"}` |
| `temperature.read` | `{}` | `{"value": float, "unit": "C"}` |
| `presence.read` | `{}` | `{"present", "moving", "stationary", "distance_cm"}` |
| `display.show` | `{"text": "1..64 chars"}` | `{}` |
| `display.clear` | `{}` | `{}` |
| `buzzer.beep` | `{"duration_ms": 10..2000}` | `{}` |

## Eventos (ESP32 -> Python)

- `system.challenge`: `{"nonce": "<hex>"}` (apenas Wi-Fi, ao conectar).
- `presence.changed`: `{"present": bool, "distance_cm": int}`.
- `temperature.reading`: `{"value": float, "unit": "C"}` (a cada 30 s).

## Códigos de erro

`unauthorized`, `already_authed`, `invalid_params`, `unavailable`, `unknown_command`.

## Deduplicação e heartbeat

- **Firmware:** cache circular dos últimos `16` comandos não-`system` (`message_id` -> resposta).
- **Python:** janela deslizante de `256` `message_id`s recebidos (`DuplicateFilter`).
- **Heartbeat:** ping após `10 s` de silêncio; `25 s` sem recepção encerra e dispara reconexão.
- **Autenticação Wi-Fi:** desafio único por conexão, `HMAC-SHA256(DEVICE_TOKEN, nonce)` em tempo constante. **Sem TLS** (ver [SECURITY.md](SECURITY.md)).
