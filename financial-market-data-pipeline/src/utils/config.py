"""
config.py - Central configuration loader
----------------------------------------
Loads all settings from .env and makes them available
as a single Config object throughout the project.

WHY: Centralized config avoids hardcoding values everywhere.
Any change to a path or setting only needs to happen in .env.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root (works from any subfolder)
ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")


class Config:
    """Central configuration object loaded from .env"""

    # --- Paths ---
    ROOT_DIR: Path = ROOT_DIR
    DATABASE_PATH: Path = ROOT_DIR / os.getenv("DATABASE_PATH", "data/financial_market.db")
    RAW_DATA_PATH: Path = ROOT_DIR / os.getenv("RAW_DATA_PATH", "data/raw")
    PROCESSED_DATA_PATH: Path = ROOT_DIR / os.getenv("PROCESSED_DATA_PATH", "data/processed")
    LOG_PATH: Path = ROOT_DIR / os.getenv("LOG_PATH", "logs")

    # --- Symbols ---
    STOCK_SYMBOLS: list = os.getenv("STOCK_SYMBOLS", "AAPL,TSLA").split(",")
    CRYPTO_SYMBOLS: list = os.getenv("CRYPTO_SYMBOLS", "bitcoin,ethereum").split(",")
    BINANCE_PAIRS: list = os.getenv("BINANCE_PAIRS", "BTCUSDT,ETHUSDT").split(",")

    # --- API settings ---
    REQUEST_TIMEOUT: int = int(os.getenv("REQUEST_TIMEOUT", 30))
    MAX_RETRIES: int = int(os.getenv("MAX_RETRIES", 3))
    RETRY_DELAY: int = int(os.getenv("RETRY_DELAY", 5))
    HISTORY_DAYS: int = int(os.getenv("HISTORY_DAYS", 90))
    ALPHA_VANTAGE_API_KEY: str = os.getenv("ALPHA_VANTAGE_API_KEY", "demo")

    @classmethod
    def ensure_dirs(cls):
        """Create required directories if they don't exist."""
        for path in [cls.RAW_DATA_PATH, cls.PROCESSED_DATA_PATH, cls.LOG_PATH]:
            path.mkdir(parents=True, exist_ok=True)
        cls.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)


# Singleton instance used everywhere
config = Config()
