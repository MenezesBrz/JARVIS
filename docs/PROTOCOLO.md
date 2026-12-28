# Protocolo JARVIS v1

JSON Lines: um objeto UTF-8 por linha, terminado em `\n`, no máximo **1024 bytes** com a quebra. Igual no USB (115200 baud) e no TCP (porta 8765).

## Campos
| Campo | Obrigatório | Regra |
|---|---|---|
| `protocol_version` | sim | inteiro `1` |
| `message_id` | sim | 1-40 de `A-Z a-z 0-9 _ -` |
| `type` | sim | `command`, `ack`, `error`, `event` |
| `source`, `destination` | sim | `jarvis` ou `esp32` |
| `device` | sim | 1-24 de `a-z 0-9 _` |
| `action` | em `command` | idem |
| `event` | em `event` | idem |
| `reply_to` | em `ack`/`error` | `message_id` do comando |
| `data` | não | objeto |
| `timestamp` | não | inteiro; reservado (a placa não tem relógio) |

O dispositivo é identificado por `data.device_id` na resposta ao `hello` (há uma única ESP32). O PC rejeita campos desconhecidos; o firmware os ignora.

## Comandos
| device.action | data enviado | data do `ack` |
|---|---|---|
| `system.auth` | `{hmac}` | `{}` (só Wi-Fi) |
| `system.hello` | `{}` | `{device_id, firmware, capabilities}` |
| `system.ping` | `{}` | `{}` |
| `temperature.read` | `{}` | `{value, unit:"C"}` |
| `presence.read` | `{}` | `{present, moving, stationary, distance_cm}` |
| `display.show` | `{text}` 1-64 caracteres | `{}` |
| `display.clear` | `{}` | `{}` |
| `buzzer.beep` | `{duration_ms}` 10-2000 | `{}` (início do toque) |

## Eventos (ESP32 -> PC)
`system.challenge {nonce}`, `presence.changed {present, distance_cm}`, `temperature.reading {value, unit}` (a cada 30 s). Hoje o PC os recebe e permite registrar ouvintes (`on_event`); nada reage a eles automaticamente.

## Exemplo
    {"protocol_version":1,"message_id":"a1f3","type":"command","source":"jarvis","destination":"esp32","device":"buzzer","action":"beep","data":{"duration_ms":200}}
    {"protocol_version":1,"message_id":"9c2e-7","type":"ack","source":"esp32","destination":"jarvis","device":"buzzer","reply_to":"a1f3","data":{}}

## Erros
`{"code","message"}` com `unauthorized`, `invalid_params`, `unavailable`, `unknown_command`. Linhas inválidas (JSON ruim, sem identificação confiável, versão ou destino errados) são descartadas em silêncio e **não executam nada**.

## Confiabilidade
- O PC espera o `ack` por `JARVIS_HARDWARE_TIMEOUT` e **não repete** o comando; sem resposta, informa que não sabe se executou.
- A placa guarda os 16 últimos comandos: um `message_id` repetido recebe a mesma resposta sem executar de novo. O cache some se ela reiniciar.
- O PC ignora `message_id` repetidos (janela de 256).
- Ping após 10 s de silêncio; 25 s sem nada derruba a conexão. Reconexão de 1 a 30 s.

## Wi-Fi: decisão e segurança
TCP puro com JSON Lines, placa como servidor. Reaproveita o mesmo protocolo do USB, sem broker (MQTT) nem bibliotecas extras (WebSocket).

Autenticação: a placa envia `challenge`; o PC responde `HMAC-SHA256(token, nonce)` em hexadecimal. O token não trafega; há 5 s para autenticar; um erro desconecta; só um cliente autenticado; só a mesma sub-rede. O PC recusa endereços públicos.

**Limites:** não há criptografia (TLS). Quem estiver na sua rede pode ler o tráfego e, num ataque ativo, injetar comandos numa sessão já autenticada. O PC não autentica a placa. Uma rede local hostil ainda pode atrapalhar a conexão. Não use este canal para acionar algo perigoso (fechaduras, cargas de rede elétrica).
