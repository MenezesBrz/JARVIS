# Inventário de Hardware (Compra Informada)

> [!IMPORTANT]
> Todos os itens abaixo foram informados como adquiridos, mas **ainda não foram entregues nem testados fisicamente**. Modelos/variantes exatas devem ser confirmados ao receber as peças, antes de qualquer energização.

## Microcontroladores
- ESP32 DevKitC-32 (conversor USB CH340C)
- ESP32-C3 SuperMini
- Placa starter kit ESP32-S
- Raspberry Pi Pico W *(não executa o firmware ESP32)*

## Sensores e entradas
- HLK-LD2410C (sensor de presença por radar mmWave 24 GHz)
- VL53L0X (sensor de distância ToF I²C)
- MPU6050 GY-521 (acelerômetro/giroscópio I²C)
- Sensor de umidade do solo *(confirmar se é resistivo ou capacitivo)*
- Câmera OV7670 *(avaliar viabilidade; exige muitos pinos/banda)*
- Módulos transmissor/receptor IR
- Módulos de toque capacitivo TTP223
- Sensor de gesto/aproximação *(confirmar modelo exato)*
- Kit sortido de sensores *(confirmar quais modelos vieram)*

## Comunicação e interfaces
- TCA9548A (multiplexador I²C de 8 canais)
- Módulos RTC DS3231
- Módulos rádio NRF24L01+ PA/LNA
- Conversores de nível lógico *(confirmar se são bidirecionais I²C/SPI)*
- Módulo MicroSD *(confirmar regulador 5 V / lógica 3,3 V)*
- Displays/componentes I²C sortidos *(confirmar controlador exato, ex.: SSD1306)*

## Áudio
- DFPlayer Mini
- Amplificador I²S MAX98357A

## Saída e controle
- PCA9685 (controlador PWM 16 canais I²C)
- Placas relé *(confirmar tensão da bobina, optoacoplador e nível lógico)*
- Componentes de buzzer *(confirmar se é ativo ou passivo e se tem transistor driver)*

## Energia e eletrônica básica
- Placas carregadoras USB-C TP4056 *(verificar variante: com ou sem circuito de proteção DW01A/FS8205A)*
- Bateria Li-ion 18650 (anunciada como 500 mAh — **verificar qualidade/realidade da célula antes do uso**)
- Resistores, capacitores, transistores BC547/BC557, soquetes DIP, botões táteis, PCBs universais, protoboard e jumpers.

## Observação sobre temperatura
O firmware atual suporta `DS18B20` e `DHT22`, mas o modelo exato de sensor de temperatura precisa ser confirmado no kit sortido ao chegar.
