# Phase IV — C++ Compiler & Firmware Host Tests (J.A.R.V.I.S. 3.2)

**Data:** 28/12/2026  
**Estado:** **`VALIDATED (5/5 PASSED)`**

- **Toolchain instalado via `winget`:** `BrechtSanders.WinLibs.POSIX.UCRT` (`16.2.0-14.0.0-r3`) — `g++.exe (MinGW-W64 x86_64-ucrt-posix-seh, built by Brecht Sanders, r3) 16.2.0`
- **ArduinoJson reutilizado:** `firmware/esp32/.pio/libdeps/esp32dev/ArduinoJson/src/ArduinoJson.h` (v7.4.3)
- **Comando:** `.venv\Scripts\python.exe -m pytest tests\test_firmware_host.py -v`
- **Resultado:** **`5 passed in 5.61s`** (antes: `5 skipped`):
  - `test_hello_e_leitura` — **PASSED**
  - `test_duplicado_nao_executa_duas_vezes` — **PASSED**
  - `test_invalidas_nao_acionam_nada` — **PASSED**
  - `test_autenticacao_wifi` — **PASSED**
  - `test_leitor_ld2410` — **PASSED**

*(Nota: o harness C++ testa o protocolo real compilado no PC com hardware simulado; validação física na ESP32 DevKitC-32 continua pendente de entrega.)*
