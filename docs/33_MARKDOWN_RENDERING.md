# Phase V — Safe Markdown Rendering (J.A.R.V.I.S. 3.3)

**Data:** 28/12/2026 | **Estado:** **`VALIDATED`**

- Novo módulo [core/markdown_render.py](file:///c:/Users/Pichau/Desktop/JARVIS/core/markdown_render.py) (100% stdlib Python).
- **Segurança XSS:** aplica `html.escape()` em **todo** texto cru antes de converter Markdown → HTML. `<script>`, `<img>` e tags maliciosas são sempre renderizados como texto literal escapado.
- **Suporte visual:** títulos `#`–`####`, parágrafos, **negrito**, *itálico*, `` `código inline` ``, blocos ```` ```lang ````, listas ordenadas e não ordenadas, citações `>`, tabelas Markdown e links HTTP/HTTPS clicáveis.
- **Desktop (`desktop/main_window.py`):** `chat_view` migrado para `QTextBrowser` (`setOpenExternalLinks(True)`), mantendo streaming, cancelamento e escape seguro na entrada do usuário e mensagens de erro.
