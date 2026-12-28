// Firmware da ESP32 central do JARVIS (framework Arduino).
// A lógica de protocolo está em include/jarvis_protocol.h e os drivers em include/esp_hardware.h.
#include <Arduino.h>
#include <WiFi.h>

#include "config.h"
#if __has_include("secrets.h")
#include "secrets.h"
#else
#include "secrets.example.h"
#endif
#include "esp_hardware.h"
#include "jarvis_protocol.h"

EspHardware hardware;
jarvis::Protocol protocol(hardware);
jarvis::Session usb, wifi;
jarvis::LineReader usbLines, wifiLines;
WiFiServer server(TCP_PORT);
WiFiClient client;
unsigned long connectedAt = 0;
unsigned long lastWifiData = 0;
int lastPresence = -1;
unsigned long temperatureEventAt = 0;

static std::string randomHex() {
  char text[17];
  snprintf(text, sizeof(text), "%08lx%08lx", (unsigned long)esp_random(), (unsigned long)esp_random());
  return text;
}

static void sendUsb(const std::string &line) {
  if (!line.empty()) Serial.write((const uint8_t *)line.data(), line.size());
}

static void sendWifi(const std::string &line) {
  if (!line.empty() && client.connected()) client.write((const uint8_t *)line.data(), line.size());
}

static bool sameSubnet(IPAddress remote) {
  uint32_t mask = (uint32_t)WiFi.subnetMask();
  if (mask == 0) return false;
  return ((uint32_t)remote & mask) == ((uint32_t)WiFi.localIP() & mask);
}

static void serviceWifi() {
  if (strlen(WIFI_SSID) == 0 || strlen(DEVICE_TOKEN) < 16) return;  // Wi-Fi desativado
  if (WiFi.status() != WL_CONNECTED) return;
  static bool started = false;
  if (!started) {
    server.begin();
    started = true;
  }
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
  WiFiClient incoming = server.accept();
#else
  WiFiClient incoming = server.available();
#endif
  if (incoming) {
    // Um cliente por vez; quem não autenticou não bloqueia a vaga para sempre.
    bool busy = client.connected() && wifi.authed;
    if (busy || !sameSubnet(incoming.remoteIP())) {
      incoming.stop();
    } else {
      client.stop();
      client = incoming;
      wifiLines.reset();
      wifi.authed = false;
      wifi.nonce = randomHex();
      connectedAt = millis();
      lastWifiData = connectedAt;
      JsonDocument data;
      data["nonce"] = wifi.nonce;
      sendWifi(protocol.event("system", "challenge", data));
    }
  }
  if (client && !wifi.authed && millis() - connectedAt > 5000) client.stop();
  if (client.available()) lastWifiData = millis();
  if (client && wifi.authed && millis() - lastWifiData > 60000) client.stop();
  std::string line;
  for (int i = 0; i < 256 && client.available(); i++)
    if (wifiLines.feed((char)client.read(), line)) {
      sendWifi(protocol.handle(line, wifi));
      if (!wifi.authed && wifi.nonce.empty()) {  // token errado: desconecta
        client.stop();
        break;
      }
    }
}

static void emit(const char *device, const char *name, JsonDocument &data) {
  std::string line = protocol.event(device, name, data);
  sendUsb(line);
  if (wifi.authed) sendWifi(line);
}

static void publishEvents() {
  jarvis::Presence p;
  if (hardware.presence(p)) {
    int state = (p.moving ? 1 : 0) | (p.stationary ? 2 : 0);
    if (state != lastPresence) {
      lastPresence = state;
      JsonDocument data;
      data["present"] = p.present;
      data["distance_cm"] = p.distanceCm;
      emit("presence", "changed", data);
    }
  }
  float celsius;
  if (millis() - temperatureEventAt >= 30000 && hardware.temperature(celsius)) {
    temperatureEventAt = millis();
    JsonDocument data;
    data["value"] = celsius;
    data["unit"] = "C";
    emit("temperature", "reading", data);
  }
}

void setup() {
  // A serial é exclusiva do protocolo: não use Serial.print para depurar.
  Serial.setRxBufferSize(jarvis::MAX_MESSAGE_BYTES);
  Serial.begin(SERIAL_BAUD);
  hardware.begin();
  if (strlen(WIFI_SSID) > 0) {
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(true);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  }
  wifi.needsAuth = true;
  std::string bootId = randomHex().substr(0, 8);
  protocol.setBootId(bootId.c_str());
}

void loop() {
  hardware.update();
  std::string line;
  for (int i = 0; i < 256 && Serial.available(); i++)
    if (usbLines.feed((char)Serial.read(), line)) sendUsb(protocol.handle(line, usb));
  serviceWifi();
  publishEvents();
}
