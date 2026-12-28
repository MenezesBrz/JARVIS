// Protocolo JARVIS v1, sem dependência do hardware (também compila no PC para testes).
#pragma once
#include <ArduinoJson.h>
#include <stdint.h>
#include <string>
#include <string.h>

namespace jarvis {

const char *const FIRMWARE_VERSION = "0.2.0";
const size_t MAX_MESSAGE_BYTES = 1024;  // inclui a quebra de linha
const size_t MAX_DISPLAY_CHARS = 64;
const int MIN_BEEP_MS = 10, MAX_BEEP_MS = 2000;

struct Presence {
  bool present, moving, stationary;
  int distanceCm;
};

struct Hardware {
  virtual bool hasTemperature() = 0;
  virtual bool hasPresence() = 0;
  virtual bool hasDisplay() = 0;
  virtual bool hasBuzzer() = 0;
  virtual bool temperature(float &celsius) = 0;
  virtual bool presence(Presence &out) = 0;
  virtual bool displayShow(const char *text) = 0;  // "" limpa
  virtual bool beep(int durationMs) = 0;
  virtual bool checkAuth(const std::string &nonce, const char *hmacHex) = 0;
  virtual const char *deviceId() = 0;

  // Diagnósticos opcionais (implementações padrão para simuladores/testes).
  virtual unsigned long uptimeMs() { return 0; }
  virtual uint32_t freeHeap() { return 0; }
  virtual size_t initErrorCount() { return 0; }
  virtual const char *initErrorAt(size_t) { return ""; }
};

// Uma por canal (USB ou Wi-Fi).
struct Session {
  bool needsAuth = false;
  bool authed = false;
  std::string nonce;
  bool allowed() const { return !needsAuth || authed; }
};

inline bool validToken(const char *s, size_t maxLen, bool nameOnly) {
  if (!s) return false;
  size_t n = strlen(s);
  if (n == 0 || n > maxLen) return false;
  for (size_t i = 0; i < n; i++) {
    char c = s[i];
    bool ok = (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_';
    if (!nameOnly) ok = ok || (c >= 'A' && c <= 'Z') || c == '-';
    if (!ok) return false;
  }
  return true;
}

class Protocol {
 public:
  Protocol(Hardware &hw, const char *bootId = "boot") : hw_(hw), bootId_(bootId) {}

  void setBootId(const char *bootId) { bootId_ = bootId ? bootId : "boot"; }

  // Devolve a resposta (com '\n') ou "" quando a linha deve ser ignorada.
  std::string handle(const std::string &line, Session &session) {
    if (line.size() >= MAX_MESSAGE_BYTES) return "";
    JsonDocument in;
    if (deserializeJson(in, line, DeserializationOption::NestingLimit(4))) return "";
    if (!in["protocol_version"].is<int>() || in["protocol_version"].as<int>() != 1) return "";
    const char *type = in["type"] | "";
    const char *source = in["source"] | "";
    const char *destination = in["destination"] | "";
    const char *id = in["message_id"] | "";
    const char *device = in["device"] | "";
    const char *action = in["action"] | "";
    if (strcmp(type, "command") || strcmp(source, "jarvis") || strcmp(destination, "esp32")) return "";
    if (!validToken(id, 40, false) || !validToken(device, 24, true) || !validToken(action, 24, true)) return "";
    if (!in["data"].isNull() && !in["data"].is<JsonObject>()) return "";

    bool isSystem = !strcmp(device, "system");
    bool isAuth = isSystem && !strcmp(action, "auth");
    if (!session.allowed() && !isAuth) return error(id, device, "unauthorized", "autentique primeiro");

    // Comando repetido: devolve a mesma resposta sem executar de novo.
    for (const Cached &c : cache_)
      if (c.id == id) return c.reply;

    std::string reply = execute(in["data"], id, device, action, session);
    if (!isSystem) {
      cache_[next_].id = id;
      cache_[next_].reply = reply;
      next_ = (next_ + 1) % CACHE_SIZE;
    }
    return reply;
  }

  std::string event(const char *device, const char *name, JsonDocument &data) {
    JsonDocument out;
    header(out, "event", device);
    out["event"] = name;
    out["data"] = data;
    return dump(out);
  }

 private:
  static const int CACHE_SIZE = 16;
  struct Cached {
    std::string id, reply;
  };

  Hardware &hw_;
  std::string bootId_;
  unsigned long counter_ = 0;
  Cached cache_[CACHE_SIZE];
  int next_ = 0;

  void header(JsonDocument &out, const char *type, const char *device) {
    out["protocol_version"] = 1;
    out["message_id"] = bootId_ + "-" + std::to_string(++counter_);
    out["type"] = type;
    out["source"] = "esp32";
    out["destination"] = "jarvis";
    out["device"] = device;
  }

  std::string dump(JsonDocument &out) {
    std::string text;
    serializeJson(out, text);
    return text + "\n";
  }

  std::string ack(const char *id, const char *device, JsonDocument &data) {
    JsonDocument out;
    header(out, "ack", device);
    out["reply_to"] = id;
    out["data"] = data;
    return dump(out);
  }

  std::string error(const char *id, const char *device, const char *code, const char *message) {
    JsonDocument out;
    header(out, "error", device);
    out["reply_to"] = id;
    out["data"]["code"] = code;
    out["data"]["message"] = message;
    return dump(out);
  }

  std::string execute(JsonVariantConst args, const char *id, const char *device,
                      const char *action, Session &session) {
    JsonDocument data;
    data.to<JsonObject>();
    auto is = [&](const char *d, const char *a) { return !strcmp(device, d) && !strcmp(action, a); };

    if (is("system", "auth")) {
      if (session.authed) {
        return error(id, device, "already_authed", "ja autenticado");
      }
      const char *mac = args["hmac"] | "";
      session.authed = !session.nonce.empty() && hw_.checkAuth(session.nonce, mac);
      session.nonce.clear();  // cada desafio vale uma única tentativa
      if (!session.authed) return error(id, device, "unauthorized", "token incorreto");
    } else if (is("system", "ping")) {
    } else if (is("system", "hello")) {
      data["device_id"] = hw_.deviceId();
      data["firmware"] = FIRMWARE_VERSION;
      JsonArray caps = data["capabilities"].to<JsonArray>();
      if (hw_.hasTemperature()) caps.add("temperature");
      if (hw_.hasPresence()) caps.add("presence");
      if (hw_.hasDisplay()) caps.add("display");
      if (hw_.hasBuzzer()) caps.add("buzzer");
    } else if (is("system", "status")) {
      data["device_id"] = hw_.deviceId();
      data["firmware"] = FIRMWARE_VERSION;
      data["uptime_ms"] = hw_.uptimeMs();
      data["free_heap"] = hw_.freeHeap();
      JsonArray errs = data["init_errors"].to<JsonArray>();
      size_t count = hw_.initErrorCount();
      for (size_t i = 0; i < count; i++) errs.add(hw_.initErrorAt(i));
    } else if (is("temperature", "read")) {
      float celsius;
      if (!hw_.temperature(celsius)) return error(id, device, "unavailable", "sensor sem leitura");
      data["value"] = celsius;
      data["unit"] = "C";
    } else if (is("presence", "read")) {
      Presence p;
      if (!hw_.presence(p)) return error(id, device, "unavailable", "sensor sem leitura");
      data["present"] = p.present;
      data["moving"] = p.moving;
      data["stationary"] = p.stationary;
      data["distance_cm"] = p.distanceCm;
    } else if (is("display", "show")) {
      const char *text = args["text"] | "";
      // Conta caracteres UTF-8, não bytes.
      size_t chars = 0;
      for (const char *c = text; *c; c++) {
        if ((unsigned char)*c < 0x20) return error(id, device, "invalid_params", "texto invalido");
        if (((unsigned char)*c & 0xC0) != 0x80) chars++;
      }
      if (chars == 0 || chars > MAX_DISPLAY_CHARS)
        return error(id, device, "invalid_params", "texto invalido");
      if (!hw_.displayShow(text)) return error(id, device, "unavailable", "sem display");
    } else if (is("display", "clear")) {
      if (!hw_.displayShow("")) return error(id, device, "unavailable", "sem display");
    } else if (is("buzzer", "beep")) {
      if (!args["duration_ms"].is<int>()) return error(id, device, "invalid_params", "duration_ms");
      int ms = args["duration_ms"].as<int>();
      if (ms < MIN_BEEP_MS || ms > MAX_BEEP_MS) return error(id, device, "invalid_params", "duration_ms");
      if (!hw_.beep(ms)) return error(id, device, "unavailable", "sem buzzer");
    } else {
      return error(id, device, "unknown_command", "comando desconhecido");
    }
    return ack(id, device, data);
  }
};

// Junta bytes em linhas, ignora '\r' e descarta linhas longas demais.
class LineReader {
 public:
  bool feed(char c, std::string &out) {
    if (c == '\r') return false;
    if (c == '\n') {
      bool ok = !discard_ && !buffer_.empty();
      if (ok) out = buffer_;
      reset();
      return ok;
    }
    if (buffer_.size() + 1 >= MAX_MESSAGE_BYTES) {
      discard_ = true;
      buffer_.clear();
    }
    if (!discard_) buffer_ += c;
    return false;
  }
  void reset() {
    buffer_.clear();
    discard_ = false;
  }

 private:
  std::string buffer_;
  bool discard_ = false;
};

}  // namespace jarvis
