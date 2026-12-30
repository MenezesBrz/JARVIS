"""Renderizador seguro Markdown → HTML (biblioteca padrão Python).

Todos os caracteres HTML crus são escapados com `html.escape()` ANTES de aplicar
formatação Markdown — impedindo injeção de HTML/JS na interface desktop PySide6.
"""
import html
import re

_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")
_ITALIC_RE = re.compile(r"(?<!\*)\*([^*]+)\*(?!\*)")
_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
_BARE_URL_RE = re.compile(r"(?<!href=\")(?<!\">)(https?://[^\s<)\"]+)")
_ORDERED_RE = re.compile(r"^\s*\d+\.\s+(.*)$")
_UNORDERED_RE = re.compile(r"^\s*[-*•]\s+(.*)$")
_HEADING_RE = re.compile(r"^(#{1,4})\s+(.*)$")


def _format_inline(escaped: str) -> str:
    # Links Markdown [texto](https://...) primeiro (com URL já escapada).
    def _md_link(m: re.Match[str]) -> str:
        label, url = m.group(1), m.group(2)
        return f'<a href="{url}" style="color:#38bdf8;">{label}</a>'

    out = _INLINE_CODE_RE.sub(
        r'<code style="background:#0f172a;color:#7dd3fc;padding:1px 4px;border-radius:3px;">\1</code>',
        escaped,
    )
    out = _LINK_RE.sub(_md_link, out)
    out = _BOLD_RE.sub(r"<b>\1</b>", out)
    out = _ITALIC_RE.sub(r"<i>\1</i>", out)
    # Links HTTP/HTTPS crus que não estejam dentro de <a>.
    parts = re.split(r"(<a\b[^>]*>.*?</a>|<code\b[^>]*>.*?</code>)", out)
    for i in range(0, len(parts), 2):
        parts[i] = _BARE_URL_RE.sub(
            lambda m: f'<a href="{m.group(1)}" style="color:#38bdf8;">{m.group(1)}</a>',
            parts[i],
        )
    return "".join(parts)


def markdown_to_safe_html(text: str) -> str:
    """Converte Markdown em HTML seguro para exibição em QTextEdit/QTextBrowser."""
    if not text:
        return ""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").splitlines()
    blocks: list[str] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Bloco de código cercado ```lang ... ```
        if stripped.startswith("```"):
            lang = html.escape(stripped[3:].strip())
            code_lines: list[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(html.escape(lines[i]))
                i += 1
            if i < n:
                i += 1
            label = f'<div style="color:#94a3b8;font-size:8pt;margin-bottom:2px;">{lang}</div>' if lang else ""
            blocks.append(
                f'<div style="background:#0b1220;border:1px solid #334155;border-radius:4px;padding:6px 8px;margin:4px 0;">'
                f'{label}<pre style="margin:0;color:#e2e8f0;font-family:Consolas,monospace;">'
                + "\n".join(code_lines)
                + "</pre></div>"
            )
            continue

        # Título # ... ####
        hm = _HEADING_RE.match(stripped)
        if hm:
            level = len(hm.group(1))
            size = {1: "13pt", 2: "12pt", 3: "11pt", 4: "10pt"}.get(level, "10pt")
            blocks.append(
                f'<div style="font-size:{size};font-weight:700;color:#f8fafc;margin:8px 0 3px 0;">'
                f"{_format_inline(html.escape(hm.group(2)))}</div>"
            )
            i += 1
            continue

        # Citação >
        if stripped.startswith(">"):
            quote_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                quote_lines.append(_format_inline(html.escape(lines[i].strip().lstrip(">").strip())))
                i += 1
            blocks.append(
                '<blockquote style="border-left:3px solid #38bdf8;margin:4px 0;padding:2px 8px;color:#cbd5e1;">'
                + "<br/>".join(quote_lines)
                + "</blockquote>"
            )
            continue

        # Tabela Markdown | a | b |
        if stripped.startswith("|") and stripped.endswith("|") and i + 1 < n and set(lines[i + 1].strip()) <= set("|-: "):
            def _split_row(raw: str) -> list[str]:
                return [html.escape(c.strip()) for c in raw.strip().strip("|").split("|")]

            header_cells = _split_row(stripped)
            i += 2  # pula linha separadora
            body_rows: list[list[str]] = []
            while i < n and lines[i].strip().startswith("|") and lines[i].strip().endswith("|"):
                body_rows.append(_split_row(lines[i]))
                i += 1
            th = "".join(
                f'<th style="border:1px solid #334155;padding:4px 8px;background:#1e293b;text-align:left;">{_format_inline(c)}</th>'
                for c in header_cells
            )
            trs = []
            for row in body_rows:
                tds = "".join(
                    f'<td style="border:1px solid #334155;padding:4px 8px;">{_format_inline(c)}</td>'
                    for c in row
                )
                trs.append(f"<tr>{tds}</tr>")
            blocks.append(
                f'<table cellspacing="0" style="border-collapse:collapse;margin:6px 0;"><thead><tr>{th}</tr></thead>'
                f'<tbody>{"".join(trs)}</tbody></table>'
            )
            continue

        # Lista não ordenada
        if _UNORDERED_RE.match(line):
            items: list[str] = []
            while i < n:
                um = _UNORDERED_RE.match(lines[i])
                if not um:
                    break
                items.append(f"<li>{_format_inline(html.escape(um.group(1)))}</li>")
                i += 1
            blocks.append('<ul style="margin:3px 0 6px 18px;">' + "".join(items) + "</ul>")
            continue

        # Lista ordenada
        if _ORDERED_RE.match(line):
            items = []
            while i < n:
                om = _ORDERED_RE.match(lines[i])
                if not om:
                    break
                items.append(f"<li>{_format_inline(html.escape(om.group(1)))}</li>")
                i += 1
            blocks.append('<ol style="margin:3px 0 6px 18px;">' + "".join(items) + "</ol>")
            continue

        # Parágrafo normal (agrupa linhas contíguas)
        para: list[str] = []
        while i < n:
            cur = lines[i]
            cs = cur.strip()
            if (
                not cs
                or cs.startswith("```")
                or cs.startswith(">")
                or _HEADING_RE.match(cs)
                or _UNORDERED_RE.match(cur)
                or _ORDERED_RE.match(cur)
                or (cs.startswith("|") and cs.endswith("|"))
            ):
                break
            para.append(_format_inline(html.escape(cs)))
            i += 1
        blocks.append('<p style="margin:3px 0 6px 0;">' + "<br/>".join(para) + "</p>")

    return "".join(blocks)
