"""Configurações lidas do ambiente e do arquivo .env."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent


class ConfigError(Exception):
    """Configuração ausente ou inválida."""


@dataclass(frozen=True)
class Settings:
    provider: str = "anthropic"
    model: str = "claude-sonnet-5-6"
    api_key: str = field(default="", repr=False)  # nunca aparece em logs
    max_tokens: int = 8000
    timeout: float = 60.0
    history_limit: int = 40
    log_level: str = "INFO"
    data_dir: Path = BASE_DIR / "data"


def _positive_int(name: str, default: int, maximum: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    if not raw.isdecimal() or not 0 < int(raw) <= maximum:
        raise ConfigError(f"{name} deve ser um número inteiro entre 1 e {maximum}.")
    return int(raw)


def load_settings() -> Settings:
    load_dotenv(BASE_DIR / ".env", encoding="utf-8-sig")
    api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if not api_key.isascii() or any(c.isspace() for c in api_key):
        raise ConfigError("ANTHROPIC_API_KEY contém espaços ou caracteres inválidos. "
                          "Copie a chave novamente.")
    log_level = os.getenv("JARVIS_LOG_LEVEL", "").strip().upper() or Settings.log_level
    if log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise ConfigError("JARVIS_LOG_LEVEL deve ser DEBUG, INFO, WARNING, ERROR ou CRITICAL.")
    return Settings(
        provider=os.getenv("JARVIS_PROVIDER", "anthropic").strip().lower(),
        model=os.getenv("JARVIS_MODEL", "").strip() or Settings.model,
        api_key=api_key,
        max_tokens=_positive_int("JARVIS_MAX_TOKENS", Settings.max_tokens, 128_000),
        timeout=float(_positive_int("JARVIS_TIMEOUT", int(Settings.timeout), 600)),
        history_limit=_positive_int("JARVIS_HISTORY_LIMIT", Settings.history_limit, 1000),
        log_level=log_level,
    )
