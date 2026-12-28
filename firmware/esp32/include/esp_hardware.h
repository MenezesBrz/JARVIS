// Camada de hardware da ESP32: inicialização segura, sensores, atuadores e diagnósticos.
#pragma once
#include <Arduino.h>
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 4
#include <psa/crypto.h>
#else
#include <mbedtls/md.h>
#endif

#include "config.h"
#include "jarvis_protocol.h"
#include "ld2410.h"

#if TEMP_SENSOR == TEMP_DS18B20
#include <DallasTemperature.h>
#include <OneWire.h>
static OneWire oneWire(TEMP_PIN);
static DallasTemperature ds18b20(&oneWire);
#elif TEMP_SENSOR == TEMP_DHT22
#include <DHT.h>
static DHT dht(TEMP_PIN, DHT22);
#endif

#if USE_SSD1306
#include <Adafruit_SSD1306.h>
#include <Wire.h>
static Adafruit_SSD1306 oled(128, 64, &Wire, -1);
#endif

class EspHardware : public jarvis::Hardware {
 public:
  void begin() {
    initErrorCount_ = 0;

    if (BUZZER_PIN >= 0) {
      digitalWrite(BUZZER_PIN, !BUZZER_ACTIVE_LEVEL);
      pinMode(BUZZER_PIN, OUTPUT);
    }

    if (LD2410_RX_PIN >= 0) {
      Serial1.begin(LD2410_BAUD, SERIAL_8N1, LD2410_RX_PIN, LD2410_TX_PIN);
    }

#if TEMP_SENSOR != TEMP_NONE
    if (TEMP_PIN < 0) {
      recordError("temp_pin_missing");
    } else {
#if TEMP_SENSOR == TEMP_DS18B20
      ds18b20.begin();
      ds18b20.setWaitForConversion(false);
      ds18b20.requestTemperatures();
#elif TEMP_SENSOR == TEMP_DHT22
      dht.begin();
#endif
    }
#endif

#if USE_SSD1306
    if ((I2C_SDA_PIN >= 0) != (I2C_SCL_PIN >= 0)) {
      recordError("i2c_pin_mismatch");
    } else {
      if (I2C_SDA_PIN >= 0) Wire.begin(I2C_SDA_PIN, I2C_SCL_PIN);
      else Wire.begin();
      displayOk_ = oled.begin(SSD1306_SWITCHCAPVCC, OLED_ADDRESS);
      if (displayOk_) displayShow("");
      else recordError("ssd1306_init_failed");
    }
#endif

    snprintf(
        id_, sizeof(id_), "esp32-%06lx",
        (unsigned long)(ESP.getEfuseMac() >> 24) & 0xFFFFFF
    );
  }

  // Chamado a cada volta do loop: nada aqui bloqueia por muito tempo.
  void update() {
    if (beeping_ && millis() - beepStart_ >= beepMs_) {
      if (BUZZER_PIN >= 0) digitalWrite(BUZZER_PIN, !BUZZER_ACTIVE_LEVEL);
      beeping_ = false;
    }

    Ld2410Report report;
    while (LD2410_RX_PIN >= 0 && Serial1.available()) {
      if (ld2410_.feed(Serial1.read(), report)) {
        report_ = report;
        reportAt_ = millis();
        hasReport_ = true;
      }
    }

#if TEMP_SENSOR != TEMP_NONE
    if (TEMP_PIN >= 0 && millis() - tempAt_ >= 2500) {
      tempAt_ = millis();
#if TEMP_SENSOR == TEMP_DS18B20
      float value = ds18b20.getTempCByIndex(0);
      tempOk_ = value > -55 && value <= 125 && value != DEVICE_DISCONNECTED_C;
      ds18b20.requestTemperatures();
#else
      float value = dht.readTemperature();
      tempOk_ = !isnan(value);
#endif
      if (tempOk_) celsius_ = value;
    }
#endif
  }

  bool hasTemperature() override { return TEMP_SENSOR != TEMP_NONE && TEMP_PIN >= 0; }
  bool hasPresence() override { return LD2410_RX_PIN >= 0; }
  bool hasDisplay() override { return displayOk_; }
  bool hasBuzzer() override { return BUZZER_PIN >= 0; }
  const char *deviceId() override { return id_; }

  unsigned long uptimeMs() override { return millis(); }
  uint32_t freeHeap() override { return ESP.getFreeHeap(); }
  size_t initErrorCount() override { return initErrorCount_; }
  const char *initErrorAt(size_t index) override {
    return index < initErrorCount_ ? initErrors_[index] : "";
  }

  bool temperature(float &out) override {
    out = celsius_;
    return hasTemperature() && tempOk_;
  }

  bool presence(jarvis::Presence &out) override {
    if (!hasReport_ || millis() - reportAt_ > 2000) return false;  // sensor mudo
    out.present = report_.state != 0;
    out.moving = (report_.state & 1) != 0;
    out.stationary = (report_.state & 2) != 0;
    out.distanceCm = out.present ? report_.detectionCm : 0;
    return true;
  }

  bool displayShow(const char *text) override {
    if (!displayOk_) return false;
#if USE_SSD1306
    oled.clearDisplay();
    oled.setTextColor(SSD1306_WHITE);
    oled.setCursor(0, 0);
    oled.print(text);  // a fonte padrão não desenha acentos
    oled.display();
#endif
    return true;
  }

  bool beep(int durationMs) override {
    if (!hasBuzzer()) return false;
    digitalWrite(BUZZER_PIN, BUZZER_ACTIVE_LEVEL);
    beeping_ = true;
    beepStart_ = millis();
    beepMs_ = (unsigned long)durationMs;
    return true;
  }

  bool checkAuth(const std::string &nonce, const char *hmacHex) override {
    if (strlen(DEVICE_TOKEN) < 16 || strlen(hmacHex) != 64) return false;
    uint8_t mac[32];
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 4
    if (psa_crypto_init() != PSA_SUCCESS) return false;
    psa_key_attributes_t attr = PSA_KEY_ATTRIBUTES_INIT;
    psa_set_key_usage_flags(&attr, PSA_KEY_USAGE_SIGN_MESSAGE);
    psa_set_key_algorithm(&attr, PSA_ALG_HMAC(PSA_ALG_SHA_256));
    psa_set_key_type(&attr, PSA_KEY_TYPE_HMAC);
    psa_key_id_t keyId = 0;
    if (psa_import_key(&attr, (const uint8_t *)DEVICE_TOKEN, strlen(DEVICE_TOKEN), &keyId) != PSA_SUCCESS) {
      return false;
    }
    size_t macLen = 0;
    psa_status_t status = psa_mac_compute(
        keyId, PSA_ALG_HMAC(PSA_ALG_SHA_256),
        (const uint8_t *)nonce.data(), nonce.size(),
        mac, sizeof(mac), &macLen);
    psa_destroy_key(keyId);
    if (status != PSA_SUCCESS || macLen != sizeof(mac)) return false;
#else
    if (mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),
                        (const uint8_t *)DEVICE_TOKEN, strlen(DEVICE_TOKEN),
                        (const uint8_t *)nonce.data(), nonce.size(), mac) != 0) {
      return false;
    }
#endif
    char expected[65];
    for (int i = 0; i < 32; i++) snprintf(expected + 2 * i, 3, "%02x", mac[i]);
    uint8_t diff = 0;  // comparação em tempo constante
    for (int i = 0; i < 64; i++) diff |= (uint8_t)(expected[i] ^ hmacHex[i]);
    return diff == 0;
  }

 private:
  static const size_t MAX_INIT_ERRORS = 8;

  void recordError(const char *code) {
    if (initErrorCount_ < MAX_INIT_ERRORS) {
      initErrors_[initErrorCount_++] = code;
    }
  }

  Ld2410Parser ld2410_;
  Ld2410Report report_{};
  bool hasReport_ = false, beeping_ = false, tempOk_ = false, displayOk_ = false;
  unsigned long reportAt_ = 0, beepStart_ = 0, beepMs_ = 0, tempAt_ = 0;
  float celsius_ = 0;
  char id_[16] = "esp32";
  const char *initErrors_[MAX_INIT_ERRORS]{};
  size_t initErrorCount_ = 0;
};
