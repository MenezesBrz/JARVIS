# Firmware ESP32

PlatformIO com framework Arduino: bibliotecas versionadas no `platformio.ini`, compilação reprodutível e suporte a várias placas.

**Situação:** compilado para `esp32dev` (ESP32 Arduino 2.0.9, via arduino-cli). **Não testado em placa real.**

## Passos
1. Instale a extensão PlatformIO no VS Code e abra esta pasta.
2. Confira `board` no `platformio.ini`.
3. Preencha os pinos em `include/config.h` conforme a sua montagem. Todos vêm `-1` (desligados).
4. Descomente em `platformio.ini` as bibliotecas do sensor/display que usar.
5. Wi-Fi (opcional): copie `include/secrets.example.h` para `include/secrets.h`.
6. `pio run -t upload`

A serial é exclusiva do protocolo: não adicione `Serial.print` de depuração.

## Pendências que dependem do seu hardware
- Modelo exato da placa e pinos livres (ESP32-S3/C3 têm restrições diferentes).
- Sensor de temperatura: DS18B20 (precisa de resistor de pull-up no dado) ou DHT22. Outro modelo exige código novo.
- Display: só SSD1306 I2C 128x64. A fonte padrão não mostra acentos.
- LD2410C: alimentação conforme o datasheet do seu módulo (normalmente 5 V), UART em 3,3 V; TX do sensor no RX da ESP32.
- Buzzer: confira a corrente; se o módulo não tiver transistor, use um. Ajuste o nível ativo.

Antes de energizar, confira tensões nos datasheets dos módulos que você comprou.
