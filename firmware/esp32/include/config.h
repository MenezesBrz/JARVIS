// Ajuste conforme a SUA montagem. -1 significa "não ligado": o módulo fica
// indisponível e nada é acionado. Nenhum pino é presumido.
#pragma once

#define SERIAL_BAUD 115200
#define TCP_PORT 8765

// Buzzer ativo
#define BUZZER_PIN -1
#define BUZZER_ACTIVE_LEVEL HIGH  // use LOW se o seu módulo ligar em nível baixo

// LD2410C (UART1). RX_PIN recebe o TX do sensor.
#define LD2410_RX_PIN -1
#define LD2410_TX_PIN -1
#define LD2410_BAUD 256000

// Temperatura: TEMP_NONE, TEMP_DS18B20 ou TEMP_DHT22
#define TEMP_NONE 0
#define TEMP_DS18B20 1
#define TEMP_DHT22 2
#ifndef TEMP_SENSOR
#define TEMP_SENSOR TEMP_NONE
#endif
#define TEMP_PIN -1

// Display: 0 = nenhum, 1 = OLED SSD1306 I2C 128x64
#ifndef USE_SSD1306
#define USE_SSD1306 0
#endif
#define I2C_SDA_PIN -1
#define I2C_SCL_PIN -1
#define OLED_ADDRESS 0x3C
