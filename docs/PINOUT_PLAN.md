# Plano de Pinagem (Preliminar — NÃO DEFINITIVO)

> [!WARNING]
> **Todos os pinos em `firmware/esp32/include/config.h` permanecem em `-1` até o recebimento e inspeção visual da placa.** Não energize nada com base apenas nesta tabela preliminar.

## Controlador principal recomendado
**ESP32 DevKitC-32 (CH340C)** — escolhida como placa primária por ter mais GPIOs, Wi-Fi/BLE, UARTs de hardware, I²C, SPI e suporte direto ao firmware PlatformIO/Arduino (`esp32dev`).

## Cuidados gerais da ESP32 clássica (DevKitC-32)
- Evitar pinos de **strapping** (`GPIO0`, `GPIO2`, `GPIO12`, `GPIO15`) para cargas críticas.
- `GPIO34`, `GPIO35`, `GPIO36`, `GPIO39` são **somente entrada** (sem pull-up interno).
- `GPIO6`–`GPIO11` são ligados à flash interna — **nunca usar**.
- `GPIO1` e `GPIO3` são UART0 (usados pelo protocolo USB serial com o JARVIS).

## Alocação sugerida (a confirmar na montagem)

| Módulo | Interface | Pinos sugeridos (ESP32 DevKitC-32) | Observação |
|---|---|---|---|
| Comunicação PC | UART0 (USB) | TX=`GPIO1`, RX=`GPIO3` (fixos) | Exclusivo do protocolo JSON Lines |
| Display OLED SSD1306 | I²C | SDA=`GPIO21`, SCL=`GPIO22` | Padrão I²C; `3,3 V` |
| HLK-LD2410C | UART1 | RX=`GPIO16` (liga no TX do sensor), TX=`GPIO17` (opcional) | Alimentação normalmente `5 V`; lógica UART `3,3 V` — confirmar datasheet |
| Buzzer ativo | Saída digital | `GPIO25` ou `GPIO26` (via transistor BC547 se sem driver) | Conferir nível ativo (`HIGH`/`LOW`) |
| Sensor temperatura (se DS18B20/DHT22) | 1-Wire / digital | `GPIO4` | DS18B20 exige pull-up `4,7 kΩ` para `3,3 V` |
| TCA9548A / VL53L0X / MPU6050 / DS3231 | I²C | Barramento `GPIO21`/`GPIO22` | Confirmar endereços e pull-ups |

Não use estas sugestões no ESP32-C3 SuperMini nem no Raspberry Pi Pico W sem revisar a pinagem específica de cada placa.
