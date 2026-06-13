"""
logger.py - Centralized logging setup
--------------------------------------
Creates a reusable logger with:
- Console output (colored)
- File output (rotating daily logs)

WHY: Consistent log format across all modules.
Logs are stored in logs/ for debugging and monitoring.
"""

import logging
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler
from datetime import datetime


def get_logger(name: str, log_dir: Path = None) -> logging.Logger:
    """
    Returns a configured logger.
    
    Args:
        name: Usually __name__ from the calling module.
        log_dir: Folder to store log files (defaults to logs/).
    
    Returns:
        logging.Logger instance
    """
    if log_dir is None:
        log_dir = Path(__file__).resolve().parents[2] / "logs"
    
    log_dir.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(name)
    
    # Avoid adding duplicate handlers
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    # --- Formatter ---
    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # --- Console Handler ---
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(fmt)

    # --- File Handler (rotating, max 5MB per file, keep 5 backups) ---
    log_file = log_dir / f"pipeline_{datetime.now().strftime('%Y%m%d')}.log"
    file_handler = RotatingFileHandler(
        log_file, maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(fmt)

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    return logger
