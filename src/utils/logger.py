"""Sistema de logging centralizado do Auto Piano Player.

Todos os módulos obtêm seus loggers por meio de :func:`get_logger`, garantindo
um formato único e a gravação simultânea em arquivo rotativo e no console.
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

# Raiz do projeto (.../AutoPiano). Este arquivo está em src/utils/logger.py,
# portanto dois níveis acima de "src" chegamos à raiz.
_ROOT: Path = Path(__file__).resolve().parents[2]
_LOG_DIR: Path = _ROOT / "logs"
_LOG_FILE: Path = _LOG_DIR / "auto_piano.log"

_ROOT_LOGGER_NAME = "autopiano"
_DATE_FORMAT = "%H:%M:%S"
_LINE_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)-22s | %(message)s"

_configured = False


def setup_logging(level: int = logging.INFO) -> None:
    """Configura o logger raiz da aplicação (idempotente).

    Args:
        level: Nível mínimo de severidade a ser registrado.
    """
    global _configured
    if _configured:
        return

    _LOG_DIR.mkdir(parents=True, exist_ok=True)

    # Garante saída UTF-8 no console (evita mojibake com acentos no Windows).
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    formatter = logging.Formatter(_LINE_FORMAT, datefmt=_DATE_FORMAT)

    file_handler = RotatingFileHandler(
        _LOG_FILE, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger = logging.getLogger(_ROOT_LOGGER_NAME)
    logger.setLevel(level)
    logger.handlers.clear()
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    logger.propagate = False

    _configured = True


def get_logger(name: str) -> logging.Logger:
    """Retorna um logger filho nomeado, garantindo a configuração inicial.

    Args:
        name: Sufixo do logger (ex.: ``"player"`` -> ``autopiano.player``).

    Returns:
        Instância de :class:`logging.Logger` pronta para uso.
    """
    if not _configured:
        setup_logging()
    return logging.getLogger(f"{_ROOT_LOGGER_NAME}.{name}")
