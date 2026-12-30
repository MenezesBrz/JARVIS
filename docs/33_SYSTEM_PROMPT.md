# Phase VI — System Prompt & Model Behavior (J.A.R.V.I.S. 3.3)

**Data:** 28/12/2026 | **Estado:** **`IMPLEMENTED & VALIDATED`**

Atualizado [core/system_prompt.py](file:///c:/Users/Pichau/Desktop/JARVIS/core/system_prompt.py):
- Adicionada seção concisa **`APRESENTAÇÃO ADAPTATIVA`** compatível com `qwen2.5:3b`.
- Adicionado parâmetro opcional `presentation_hint` injetado dinamicamente por `Assistant.ask()` via `classify_presentation()`.
- Reforçada regra factual anti-fabricação (nunca inventar títulos honoríficos, campeonatos, datas, versões ou especificações técnicas).
