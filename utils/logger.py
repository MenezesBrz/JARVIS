"""Log em arquivo rotativo, para não poluir o terminal."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def setup_logger(data_dir: Path, level: str = "INFO") -> logging.Logger:
    data_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("jarvis")
    logger.setLevel(getattr(logging, level, logging.INFO))
    if not logger.handlers:
        handler = RotatingFileHandler(
            data_dir / "jarvis.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
    return logger
