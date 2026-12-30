# Phase IV — Adaptive Presentation Engine (J.A.R.V.I.S. 3.3)

**Data:** 28/12/2026 | **Estado:** **`IMPLEMENTED & TESTED`**

Implementado em [core/presentation.py](file:///c:/Users/Pichau/Desktop/JARVIS/core/presentation.py) (`classify_presentation()`), com 11 tipos:
`conversational`, `explanatory`, `instructional`, `technical`, `comparative`, `analytical`, `procedural`, `research`, `troubleshooting`, `summary`, `code`.

- Saudações / perguntas curtas → 1–3 frases naturais, **sem** títulos e **sem** listas.
- Comparações → tabela Markdown + trade-offs.
- Código → explicação curta + bloco cercado ```` ```linguagem ````.
- Troubleshooting / passo a passo → lista numerada clara.
- Sugestões múltiplas → introdução curta + itens separados em negrito.
