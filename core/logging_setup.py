"""Logging configuration."""
from __future__ import annotations

import logging
import logging.handlers
import sys
from pathlib import Path

from core.config import paths


def setup_logging(level: int = logging.INFO, name: str = "ccrf") -> logging.Logger:
    log_dir = paths()["logs"]
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(level)
    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s", "%Y-%m-%d %H:%M:%S"
    )
    fh = logging.handlers.RotatingFileHandler(
        log_dir / "collection.log", maxBytes=20_000_000, backupCount=5, encoding="utf-8"
    )
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)
    logger.propagate = False
    return logger
