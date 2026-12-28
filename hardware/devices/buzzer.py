"""Buzzer ativo."""
MIN_MS, MAX_MS = 10, 2000


class Buzzer:
    def __init__(self, link):
        self._link = link

    def beep(self, duration_ms: int = 200) -> None:
        if type(duration_ms) is not int or not MIN_MS <= duration_ms <= MAX_MS:
            raise ValueError(f"A duração deve ficar entre {MIN_MS} e {MAX_MS} ms.")
        self._link.request("buzzer", "beep", {"duration_ms": duration_ms})
