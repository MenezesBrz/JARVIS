# Phase VI — Hardware Readiness (J.A.R.V.I.S. 3.2)

**Data:** 28/12/2026  
**Estado:** **`PENDING HARDWARE`** (ESP32 DevKitC-32 CH340C e sensores adquiridos, aguardando entrega).

- Software pronto e testado com simuladores (`tests/fake_esp32.py`, `tests/test_hardware.py`, `tests/test_protocol.py`, `tests/test_phase4_5_hardware_registry.py`): `SerialManager`, `TcpTransport`, `ConnectionManager`, `HardwareRegistry`, `ActionRegistry` e `ToolOrchestrator`.
- Checklist físico ao receber a placa: driver CH340C → confirmar porta `COMx` → gravar firmware v0.2.0 (`platformio.ini`, `esp32dev`, `BUILD VERIFIED` na Fase 3.1) → validar `system.hello` / `temperature.read` / reconexão → só então testar periféricos 3,3V (nunca ligar 5V direto em GPIO).
