# Changelog

## [Unreleased] — Mega Engineering Mission (Phases 3.2, 4, 5, 6, 7 + Desktop)

### Added
- `hardware/registry.py`: `DeviceState`, `DeviceDescriptor`, `HardwareRegistry` e interfaces abstratas de sensores/periféricos.
- `hardware/peripherals.py`: `GenericTemperatureDriver`, `SimulatedMPU6050`, `SimulatedDFPlayer`, `SimulatedTCA9548A`, `BuzzerAdapter` e `build_inventory_registry()`.
- `hardware/communication/serial_manager.py`: `list_serial_ports()` com detecção de VID CH340C/CP210x/ESP32.
- `core/tool_orchestrator.py`: `ToolOrchestrator`, `PendingToolRequest`, `OrchestrationResult` com confirmação humana obrigatória e roteamento seguro de linguagem natural.
- `voice/__init__.py` e `voice/pipeline.py`: subsistema modular push-to-talk com `VoiceState`, `VoicePipeline`, `detect_voice_backends()` e `persist_audio=False`.
- `desktop/`: JARVIS Desktop Command Center em PySide6 (8 seções, execução em background, fila de confirmação de ações) e `requirements-desktop.txt`.
- Testes: `tests/test_phase4_5_hardware_registry.py`, `tests/test_tool_orchestrator.py`, `tests/test_voice.py`, `tests/test_desktop.py`.
- Documentação: `HARDWARE_INTEGRATION.md`, `VOICE_INTERFACE.md`, `DESKTOP_APPLICATION.md`, `SECURITY_REVIEW.md`, `INSTALLATION_GUIDE.md`, `TROUBLESHOOTING.md`, `CHANGELOG.md`.

### Changed
- `.gitignore`: adicionados `build/` e `dist/` para empacotamento PyInstaller.
- `.venv`: instalados `pyserial==3.5` e `pip-audit==2.10.1` (`No known vulnerabilities found`).
