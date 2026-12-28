// SIMULADOR para testes no PC: executa o protocolo real com hardware falso.
// Uso: harness            -> canal tipo USB
//      harness NONCE MAC  -> canal tipo Wi-Fi (o teste informa o HMAC esperado)
//      harness --ld2410 HEX
#include <cstdlib>
#include <iostream>

#include "jarvis_protocol.h"
#include "ld2410.h"

struct Fake : jarvis::Hardware {
  std::string mac;
  int beeps = 0;
  bool hasTemperature() override { return true; }
  bool hasPresence() override { return false; }
  bool hasDisplay() override { return true; }
  bool hasBuzzer() override { return true; }
  bool temperature(float &c) override { c = 25.5f; return true; }
  bool presence(jarvis::Presence &) override { return false; }
  bool displayShow(const char *) override { return true; }
  bool beep(int) override { std::cerr << "beep " << ++beeps << std::endl; return true; }
  bool checkAuth(const std::string &, const char *hex) override { return mac == hex; }
  const char *deviceId() override { return "esp32-simulada"; }
};

int main(int argc, char **argv) {
  if (argc == 3 && std::string(argv[1]) == "--ld2410") {
    Ld2410Parser parser;
    Ld2410Report r;
    std::string hex = argv[2];
    for (size_t i = 0; i + 1 < hex.size(); i += 2)
      if (parser.feed((uint8_t)strtol(hex.substr(i, 2).c_str(), nullptr, 16), r))
        std::cout << (int)r.state << " " << r.movingCm << " " << r.stationaryCm << " " << r.detectionCm << std::endl;
    return 0;
  }
  Fake hw;
  jarvis::Session session;
  if (argc == 3) {
    session.needsAuth = true;
    session.nonce = argv[1];
    hw.mac = argv[2];
  }
  jarvis::Protocol protocol(hw, "boot");
  jarvis::LineReader reader;
  std::string line;
  int c;
  while ((c = std::cin.get()) != EOF)
    if (reader.feed((char)c, line)) std::cout << protocol.handle(line, session) << std::flush;
}
