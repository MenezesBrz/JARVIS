"""Log em arquivo rotativo com redação básica de segredos."""
import logging
import os
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

_SECRET_PATTERNS = (
    re.compile(r"(sk-ant-[A-Za-z0-9_-]{8,})"),
    re.compile(r"(sk-[A-Za-z0-9_-]{16,})"),
    re.compile(r"(ghp_[A-Za-z0-9]{20,})"),
    re.compile(r"(?i)(bearer\s+)[^\s,;\"']+"),
    re.compile(
        r"(?i)((?:api[_-]?key|token|secret|password|senha|hmac)\s*[=:]\s*)"
        r"([^\s,;\"'}]+)"
    ),
)


def redact_secrets(text: str) -> str:
    """Mascara tokens, chaves de API e valores de credenciais em texto."""
    result = text
    result = _SECRET_PATTERNS[0].sub("[REDACTED_KEY]", result)
    result = _SECRET_PATTERNS[1].sub("[REDACTED_KEY]", result)
    result = _SECRET_PATTERNS[2].sub("[REDACTED_TOKEN]", result)
    result = _SECRET_PATTERNS[3].sub(r"\1[REDACTED]", result)
    result = _SECRET_PATTERNS[4].sub(r"\1[REDACTED]", result)
    return result


class SecretRedactingFilter(logging.Filter):
    """Impede que segredos conhecidos sejam gravados no arquivo de log."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
            redacted = redact_secrets(rendered)
            if redacted != rendered:
                record.msg = redacted
                record.args = ()
        except Exception:
            pass
        return True


def restrict_file_permissions(path: Path) -> None:
    """Em sistemas POSIX, restringe leitura/escrita apenas ao dono (0o600)."""
    if os.name != "nt" and path.exists():
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass


def setup_logger(data_dir: Path, level: str = "INFO") -> logging.Logger:
    data_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("jarvis")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    if not logger.handlers:
        log_path = data_dir / "jarvis.log"
        handler = RotatingFileHandler(
            log_path, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
        handler.addFilter(SecretRedactingFilter())
        logger.addHandler(handler)
        restrict_file_permissions(log_path)
    return logger
