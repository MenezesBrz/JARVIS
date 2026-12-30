
"""Configurações lidas do ambiente e do arquivo .env."""
import math
import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
VALID_PROVIDERS = frozenset({"ollama", "anthropic", "simulado"})
VALID_LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})
VALID_HARDWARE_MODES = frozenset({"off", "serial", "wifi"})
VALID_WEB_PROVIDERS = frozenset({"offline", "searxng"})


class ConfigError(Exception):
    """Configuração ausente ou inválida."""


@dataclass(frozen=True)
class Settings:
    provider: str = "ollama"
    ollama_model: str = "qwen2.5:3b"
    anthropic_model: str = "claude-sonnet-5-6"
    api_key: str = field(default="", repr=False)
    max_tokens: int = 8000
    ollama_num_ctx: int = 4096
    ollama_num_predict: int = 1024
    ollama_temperature: float | None = 0.25
    ollama_top_p: float | None = 0.85
    ollama_repeat_penalty: float | None = 1.12
    ollama_think: bool = False
    ollama_keep_alive: str = "5m"
    ollama_stream: bool = False
    timeout: float = 180.0
    history_limit: int = 40
    log_level: str = "INFO"
    data_dir: Path = BASE_DIR / "data"
    ollama_url: str = "http://localhost:11434/api/chat"
    hardware: str = "off"
    serial_port: str = "auto"
    serial_baud: int = 115200
    wifi_host: str = ""
    wifi_port: int = 8765
    device_token: str = field(default="", repr=False)
    hardware_timeout: float = 3.0
    web_enabled: bool = False
    web_provider: str = "offline"
    searxng_url: str = ""
    searxng_engines: str = ""
    web_language: str = "pt-BR"
    web_timeout: float = 8.0
    web_max_results: int = 5

    def ollama_base_url(self) -> str:
        """Retorna a URL base do servidor Ollama (sem /api/chat)."""
        url = self.ollama_url.rstrip("/")
        if url.endswith("/api/chat"):
            return url[: -len("/api/chat")]
        return url

    def ollama_chat_url(self) -> str:
        """Retorna o endpoint /api/chat normalizado do Ollama."""
        url = self.ollama_url.rstrip("/")
        if url.endswith("/api/chat"):
            return url
        return f"{url}/api/chat"


def _positive_int(name: str, default: int, maximum: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    if not raw.isdecimal() or not 0 < int(raw) <= maximum:
        raise ConfigError(
            f"{name} deve ser um número inteiro entre 1 e {maximum}."
        )
    return int(raw)


def _positive_float(
    name: str, default: float, minimum: float, maximum: float
) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError as error:
        raise ConfigError(
            f"{name} deve ser um número entre {minimum} e {maximum}."
        ) from error
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ConfigError(
            f"{name} deve ser um número entre {minimum} e {maximum}."
        )
    return value


def _optional_float(
    name: str, minimum: float, maximum: float
) -> float | None:
    raw = os.getenv(name, "").strip()
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError as error:
        raise ConfigError(
            f"{name} deve ser um número entre {minimum} e {maximum}."
        ) from error
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ConfigError(
            f"{name} deve ser um número entre {minimum} e {maximum}."
        )
    return value


def _bool_option(name: str, default: bool) -> bool:
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    if raw in {"1", "true", "sim", "yes", "on"}:
        return True
    if raw in {"0", "false", "nao", "não", "no", "off"}:
        return False
    raise ConfigError(f"{name} deve ser true/false (ou sim/não, 1/0).")


def _validate_http_url(name: str, url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ConfigError(
            f"{name} deve ser uma URL HTTP/HTTPS válida com host."
        )
    if parsed.username or parsed.password:
        raise ConfigError(f"{name} não deve conter credenciais na URL.")
    try:
        port = parsed.port
    except ValueError as error:
        raise ConfigError(f"{name} possui uma porta inválida.") from error
    if port is not None and not 1 <= port <= 65535:
        raise ConfigError(f"{name} possui uma porta fora de 1-65535.")
    return url.rstrip("/")


def _model(name: str, default: str, claude: bool) -> str:
    """Lê o modelo específico, mantendo compatibilidade com JARVIS_MODEL."""
    specific = os.getenv(name, "").strip()
    if specific:
        return specific

    legacy = os.getenv("JARVIS_MODEL", "").strip()
    if legacy and legacy.startswith("claude-") == claude:
        return legacy

    return default


def _hardware_options() -> dict:
    """Lê e valida as opções da ESP32 (desligada por padrão)."""
    mode = os.getenv("JARVIS_HARDWARE", "").strip().lower() or Settings.hardware
    if mode not in VALID_HARDWARE_MODES:
        raise ConfigError("JARVIS_HARDWARE deve ser off, serial ou wifi.")

    host = os.getenv("JARVIS_WIFI_HOST", "").strip()
    token = os.getenv("JARVIS_DEVICE_TOKEN", "").strip()
    if mode == "wifi":
        if not host:
            raise ConfigError("Defina JARVIS_WIFI_HOST com o IP da ESP32.")
        if (
            len(token) < 16
            or not token.isascii()
            or any(c.isspace() or ord(c) < 32 for c in token)
        ):
            raise ConfigError(
                "JARVIS_DEVICE_TOKEN precisa ter ao menos 16 caracteres ASCII "
                "sem espaços ou caracteres de controle."
            )

    return {
        "hardware": mode,
        "serial_port": os.getenv("JARVIS_SERIAL_PORT", "").strip()
        or Settings.serial_port,
        "serial_baud": _positive_int(
            "JARVIS_SERIAL_BAUD", Settings.serial_baud, 2_000_000
        ),
        "wifi_host": host,
        "wifi_port": _positive_int("JARVIS_WIFI_PORT", Settings.wifi_port, 65535),
        "device_token": token,
        "hardware_timeout": _positive_float(
            "JARVIS_HARDWARE_TIMEOUT", Settings.hardware_timeout, 0.2, 30.0
        ),
    }


def _web_options() -> dict:
    """Lê e valida opções de busca web (desativadas por padrão)."""
    enabled = _bool_option("JARVIS_WEB_ENABLED", Settings.web_enabled)
    provider = (
        os.getenv("JARVIS_WEB_PROVIDER", "").strip().lower()
        or ("searxng" if enabled and os.getenv("JARVIS_SEARXNG_URL", "").strip() else Settings.web_provider)
    )
    if provider not in VALID_WEB_PROVIDERS:
        raise ConfigError(
            f"JARVIS_WEB_PROVIDER desconhecido: {provider}. Use offline ou searxng."
        )

    raw_searxng = os.getenv("JARVIS_SEARXNG_URL", "").strip()
    searxng_url = ""
    if raw_searxng:
        searxng_url = _validate_http_url("JARVIS_SEARXNG_URL", raw_searxng)
    elif enabled and provider == "searxng":
        raise ConfigError(
            "Defina JARVIS_SEARXNG_URL ao ativar JARVIS_WEB_ENABLED=true com SearXNG."
        )

    return {
        "web_enabled": enabled,
        "web_provider": provider,
        "searxng_url": searxng_url,
        "searxng_engines": os.getenv("JARVIS_SEARXNG_ENGINES", "").strip(),
        "web_language": os.getenv("JARVIS_WEB_LANGUAGE", "").strip()
        or Settings.web_language,
        "web_timeout": _positive_float(
            "JARVIS_WEB_TIMEOUT", Settings.web_timeout, 0.5, 60.0
        ),
        "web_max_results": _positive_int(
            "JARVIS_WEB_MAX_RESULTS", Settings.web_max_results, 25
        ),
    }


def load_settings() -> Settings:
    load_dotenv(BASE_DIR / ".env", encoding="utf-8-sig")

    provider = (
        os.getenv("JARVIS_PROVIDER", "").strip().lower()
        or Settings.provider
    )
    if provider not in VALID_PROVIDERS:
        raise ConfigError(
            f"JARVIS_PROVIDER desconhecido: {provider}. "
            "Use ollama, simulado ou anthropic."
        )

    # Credenciais de um provedor só são validadas quando esse provedor está ativo.
    api_key = ""
    if provider == "anthropic":
        api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
        if not api_key.isascii() or any(c.isspace() for c in api_key):
            raise ConfigError(
                "ANTHROPIC_API_KEY contém espaços ou caracteres inválidos. "
                "Copie a chave novamente."
            )

    log_level = (
        os.getenv("JARVIS_LOG_LEVEL", "").strip().upper()
        or Settings.log_level
    )
    if log_level not in VALID_LOG_LEVELS:
        raise ConfigError(
            "JARVIS_LOG_LEVEL deve ser DEBUG, INFO, WARNING, ERROR ou CRITICAL."
        )

    num_ctx = _positive_int(
        "JARVIS_OLLAMA_NUM_CTX",
        Settings.ollama_num_ctx,
        131_072,
    )
    num_predict = _positive_int(
        "JARVIS_OLLAMA_NUM_PREDICT",
        Settings.ollama_num_predict,
        32_768,
    )
    if provider == "ollama" and num_predict >= num_ctx:
        raise ConfigError(
            "JARVIS_OLLAMA_NUM_PREDICT deve ser menor que "
            "JARVIS_OLLAMA_NUM_CTX."
        )

    raw_ollama_url = (
        os.getenv("JARVIS_OLLAMA_URL", "").strip() or Settings.ollama_url
    )
    ollama_url = _validate_http_url("JARVIS_OLLAMA_URL", raw_ollama_url)

    return Settings(
        **_hardware_options(),
        **_web_options(),
        ollama_url=ollama_url,
        provider=provider,
        ollama_model=_model(
            "JARVIS_OLLAMA_MODEL",
            Settings.ollama_model,
            claude=False,
        ),
        anthropic_model=_model(
            "JARVIS_ANTHROPIC_MODEL",
            Settings.anthropic_model,
            claude=True,
        ),
        api_key=api_key,
        max_tokens=_positive_int(
            "JARVIS_MAX_TOKENS",
            Settings.max_tokens,
            128_000,
        ),
        ollama_num_ctx=num_ctx,
        ollama_num_predict=num_predict,
        ollama_temperature=_optional_float("JARVIS_OLLAMA_TEMPERATURE", 0.0, 2.0)
        if os.getenv("JARVIS_OLLAMA_TEMPERATURE", "").strip()
        else Settings.ollama_temperature,
        ollama_top_p=_optional_float("JARVIS_OLLAMA_TOP_P", 0.0, 1.0)
        if os.getenv("JARVIS_OLLAMA_TOP_P", "").strip()
        else Settings.ollama_top_p,
        ollama_repeat_penalty=_optional_float(
            "JARVIS_OLLAMA_REPEAT_PENALTY", 0.5, 2.0
        )
        if os.getenv("JARVIS_OLLAMA_REPEAT_PENALTY", "").strip()
        else Settings.ollama_repeat_penalty,
        ollama_think=_bool_option("JARVIS_OLLAMA_THINK", Settings.ollama_think),
        ollama_keep_alive=os.getenv("JARVIS_OLLAMA_KEEP_ALIVE", "").strip()
        or Settings.ollama_keep_alive,
        ollama_stream=_bool_option("JARVIS_OLLAMA_STREAM", Settings.ollama_stream),
        timeout=_positive_float("JARVIS_TIMEOUT", Settings.timeout, 1.0, 600.0),
        history_limit=_positive_int(
            "JARVIS_HISTORY_LIMIT",
            Settings.history_limit,
            1000,
        ),
        log_level=log_level,
    )
