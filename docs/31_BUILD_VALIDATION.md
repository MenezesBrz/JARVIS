# Phase 13 — Build & Distribution Validation (J.A.R.V.I.S. 3.1)

**Data:** 28/12/2026  
**Estado:** **`PASS`**

- **Build command:** `.venv-desktop\Scripts\pyinstaller.exe --noconfirm --clean --onedir --windowed --name JARVISCommandCenter --distpath dist_3_1 --paths . --hidden-import serial.tools.list_ports --hidden-import api.server --hidden-import core.knowledge --hidden-import core.deterministic --hidden-import web_intelligence --add-data "docs;docs" --add-data "README.md;." --add-data "benchmarks/results/latest.json;benchmarks/results" --exclude-module anthropic --exclude-module pytest desktop\app.py`
- **Resultado:** `exit 0` (`2m6s`, PyInstaller `6.22.3`, Python `3.13.17`).
- **Artefato:** `dist_3_1\JARVISCommandCenter\JARVISCommandCenter.exe` (`2.579.198` bytes; pacote total **`100.146.599` bytes / ~95,5 MB**).
- **Smoke test (`QT_QPA_PLATFORM=offscreen`):** **`SMOKE_RUNNING_AFTER_3S=True`**, sem encerramento prematuro.
- **Recursos em `_internal\`:** `docs=True`, `benchmarks/results/latest.json=True`.
- **Builds anteriores preservados:** `dist=True`, `dist_2_1_1=True`, `dist_2_2=True`, `dist_3_0=True`.
