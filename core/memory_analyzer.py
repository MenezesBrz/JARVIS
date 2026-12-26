
"""Identifica informações potencialmente úteis para memória."""

import re
import unicodedata


PATTERNS = {
    "estudos": [
        r"\bestou estudando\b",
        r"\bestudo\b",
        r"\bestou aprendendo\b",
        r"\bmeu curso\b",
        r"\bminha formacao\b",
    ],
    "projetos": [
        r"\bmeu projeto\b",
        r"\bestou desenvolvendo\b",
        r"\bestou construindo\b",
        r"\bestou trabalhando no projeto\b",
    ],
    "preferencias": [
        r"\bgosto de\b",
        r"\bnao gosto de\b",
        r"\bprefiro\b",
        r"\btenho interesse em\b",
    ],
    "objetivos": [
        r"\bmeu objetivo\b",
        r"\bquero trabalhar com\b",
        r"\bpretendo\b",
        r"\bquero aprender\b",
    ],
}


def normalize(text: str) -> str:
    """Remove acentos e normaliza espaços."""

    text = unicodedata.normalize("NFKD", text.lower())

    text = "".join(
        char for char in text
        if not unicodedata.combining(char)
    )

    return " ".join(text.split())


class MemoryAnalyzer:
    """Analisa mensagens e identifica possíveis memórias."""

    def analyze(self, text: str) -> tuple[str, str] | None:
        """Retorna (categoria, conteúdo) ou None."""

        text = text.strip()

        if not text:
            return None

        normalized = normalize(text)

        if len(text) > 1000:
            return None

        for category, patterns in PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, normalized):
                    return category, text

        return None
