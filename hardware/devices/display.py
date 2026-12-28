"""Display de texto."""
MAX_TEXT = 64


class Display:
    def __init__(self, link):
        self._link = link

    def show(self, text: str) -> None:
        if not isinstance(text, str) or not 0 < len(text) <= MAX_TEXT or not text.isprintable():
            raise ValueError(f"Use de 1 a {MAX_TEXT} caracteres, sem quebras de linha.")
        self._link.request("display", "show", {"text": text})

    def clear(self) -> None:
        self._link.request("display", "clear")
