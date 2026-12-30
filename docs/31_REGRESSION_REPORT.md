# Phase 12 — Regression & Compatibility Report (J.A.R.V.I.S. 3.1)

**Data:** 28/12/2026  
**Estado:** **`PASS (ZERO REGRESSIONS)`**

## Resultados comparativos
| Ambiente | Comando | Resultado 3.0 | Resultado 3.1 | Delta |
|---|---|---|---|---|
| `.venv` (Python `3.15.0`) | `.venv\Scripts\python.exe -m pytest -q` | `245 passed, 6 skipped` | **`245 passed, 6 skipped in 49.35s`** | `0` regressões |
| `.venv-desktop` (Python `3.13.17`) | `pytest tests\test_web_*.py tests\test_desktop.py -v` | `42 passed` | **`42 passed in 5.11s`** | `0` regressões |
| `pip check` (`.venv`) | `.venv\Scripts\python.exe -m pip check` | `No broken requirements found.` | **`No broken requirements found.`** | íntegro |

## Explicação dos 6 `skipped` (`.venv`)
- **5 `skipped`:** `tests/test_firmware_host.py` (`g++` não instalado no Windows).
- **1 `skipped`:** `tests/test_desktop.py` (`PySide6` isolado em `.venv-desktop`, onde **passou**).
