# Guia de Instalação e Reprodução

## 1. JARVIS Terminal Core (`.venv`, Python 3.15)
```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if (!(Test-Path .env)) { copy .env.example .env }
.\.venv\Scripts\python.exe main.py
```

## 2. JARVIS Desktop Command Center (`.venv-desktop`, Python 3.13)
```powershell
& "C:\Users\Pichau\AppData\Local\Programs\Python\Python313\python.exe" -m venv .venv-desktop
.\.venv-desktop\Scripts\python.exe -m pip install -r requirements-desktop.txt pytest
.\.venv-desktop\Scripts\python.exe -m desktop.app
```

## 3. Gerar executável Windows (`.exe`)
```powershell
.\.venv-desktop\Scripts\pyinstaller.exe --noconfirm --clean --onedir --windowed --name JARVISCommandCenter --paths . --hidden-import serial.tools.list_ports --exclude-module anthropic --exclude-module pytest desktop\app.py
```
Saída: `dist\JARVISCommandCenter\JARVISCommandCenter.exe`.

## 4. Firmware ESP32 (PlatformIO Core 6.2.0)
```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -d firmware\esp32
```

## 5. Testes
```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv-desktop\Scripts\python.exe -m pytest tests\test_desktop.py -v
```
