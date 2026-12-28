# Roteiro de Integração de Hardware

Todas as fases abaixo dependem da entrega e inspeção visual das peças físicas.

| Fase | Escopo | Critério de conclusão |
|---|---|---|
| **A** | Comunicação básica ESP32 via USB (`system.hello`, `system.ping`, `system.status`) | `JARVIS_HARDWARE=serial` conecta e `/hardware` exibe `device_id` e `firmware` |
| **B** | Identificação e diagnóstico | `/status` mostra `ESP32: Conectada`, sem erros em `init_errors` |
| **C** | Sensor de presença HLK-LD2410C (UART1) | `/presenca` e eventos `presence.changed` confirmados com movimento real |
| **D** | Sensor de temperatura (confirmar DS18B20/DHT22) | `/temperatura` com leitura coerente comparada a termômetro de referência |
| **E** | Display OLED SSD1306 (I²C) | `/display Teste` visível fisicamente; falha de OLED não derruba o firmware |
| **F** | Buzzer ativo e áudio (DFPlayer/MAX98357A) | `/buzzer 100` confirmado; driver com transistor se necessário |
| **G** | Sensores adicionais (VL53L0X, MPU6050, toque TTP223, RTC DS3231, TCA9548A) | Um módulo por vez, cada driver validado e isolado no protocolo |
| **H** | Periféricos avançados (Wi-Fi TCP, PCA9685, nós secundários ESP32-C3/Pico W) | Testes em rede local isolada; avaliar TLS/MQTT apenas quando houver múltiplos nós |

**Regra de segurança:** sempre valide a tensão com multímetro antes de conectar cada módulo à ESP32.
