# Compatibilidade Elétrica e Segurança de Energia

> [!CAUTION]
> **Os pinos da ESP32 trabalham em lógica de 3,3 V e NÃO são tolerantes a 5 V.** Sempre confirme tensão e pinagem no datasheet/serigrafia do módulo recebido antes de conectar.

## Seleção de controlador

| Placa | Uso recomendado | Compatibilidade com firmware atual |
|---|---|---|
| **ESP32 DevKitC-32 (CH340C)** | **Controlador primário** | Alta (`esp32dev` / PlatformIO) |
| ESP32-S (starter kit) | Reserva ou nó secundário | Média (confirmar variante exata S vs S2/S3) |
| ESP32-C3 SuperMini | Nó compacto secundário | Parcial (poucos GPIOs, pinagem e UART diferentes) |
| Raspberry Pi Pico W | Periférico independente futuro | **Incompatível** com firmware ESP32 (exigiria firmware próprio) |

## Matriz preliminar de compatibilidade elétrica

| Módulo | Alimentação típica | Lógica | Cuidados obrigatórios |
|---|---|---|---|
| HLK-LD2410C | **5 V** (confirmar) | **3,3 V** UART | Confirmar pino TX/RX e nível no datasheet do lote recebido |
| OLED SSD1306 I²C | 3,3 V (alguns 3,3–5 V) | 3,3 V | Confirmar endereço (`0x3C`/`0x3D`) e se há pull-up |
| VL53L0X | 2,8–5 V (com regulador) | 3,3 V I²C | Verificar versão da placa |
| MPU6050 (GY-521) | 3,3–5 V (com regulador) | 3,3 V I²C | Conectar `VCC` em 3,3 V ou 5 V conforme regulador presente |
| DS3231 | 3,3–5 V | 3,3 V I²C | **Atenção:** placas ZS-042 com bateria CR2032 podem tentar carregar bateria não recarregável em 5 V — verificar circuito |
| TCA9548A | 1,65–5,5 V | segue VCC | Alimentar com 3,3 V para casar com ESP32 |
| DFPlayer Mini | 3,2–5 V (comum 5 V) | 3,3 V tolerada c/ resistor 1 kΩ | Alto pico de corrente no alto-falante; usar fonte separada |
| MAX98357A | 2,5–5,5 V | 3,3 V I²S | Verificar potência do alto-falante e corrente da fonte |
| NRF24L01+ PA/LNA | **3,3 V estrito** | 3,3 V (SPI 5V-tol em alguns sinais) | Nunca ligar em 5 V; adicionar capacitor (10–100 µF) perto do módulo |
| MicroSD module | Muitos pedem **5 V** | Conversor integrado em alguns | Confirmar se aceita 3,3 V |
| PCA9685 | 3,3 V lógica / V+ separado para servos | 3,3 V | **Nunca** alimentar servos pelo pino 3V3 da ESP32 |
| Placas relé | 5 V na bobina (comum) | Pode exigir 5 V ou optoacoplador | Verificar disparo (`HIGH`/`LOW`) e nunca ligar rede AC sem isolamento/formação |
| Buzzer | Depende do módulo | Transistor se > ~12 mA | Não ligar buzzer passivo/alto consumo direto no GPIO |
| OV7670 | 3,3 V | 3,3 V | Exige clock externo/muitos pinos; **não recomendado** para a ESP32 DevKitC-32 sem FIFO/ESP32-CAM |

## Segurança de bateria (TP4056 + 18650)

1. **Verifique se a TP4056 tem proteção (DW01A + FS8205A).** Placas TP4056 simples só carregam — não protegem contra descarga excessiva/curto.
2. **A TP4056 NÃO fornece saída regulada de 3,3 V ou 5 V.** Sua saída acompanha a tensão da célula (~3,0 V a 4,2 V). É obrigatório um regulador adequado.
3. **Verifique a célula 18650 anunciada como 500 mAh:** células de baixíssima capacidade rotuladas como 18650 frequentemente são recicladas ou de qualidade incerta. **Não** carregue em 1 A (corrente padrão da maioria das TP4056, ajustada por resistor `Rprog = 1,2 kΩ`) uma célula de 500 mAh — isso excede `1C` e pode superaquecer!
4. Nunca deixe bateria Li-ion carregando sem supervisão, sem proteção física ou diretamente sobre material inflamável.
