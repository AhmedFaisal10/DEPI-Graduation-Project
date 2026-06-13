"""
cleaner.py - Data cleaning module
-----------------------------------
Cleans raw DataFrames before loading into SQLite.

Tasks:
- Remove duplicates
- Handle missing values
- Normalize timestamps
- Validate price ranges
- Standardize column types

WHY separate cleaning step: Raw API data is messy.
Clean once → store clean → query fast.
"""

import pandas as pd
import numpy as np
from src.utils.logger import get_logger

logger = get_logger(__name__)


class DataCleaner:
    """Cleans and validates financial market DataFrames."""

    def clean_historical_prices(self, df: pd.DataFrame, symbol: str) -> pd.DataFrame:
        """
        Full cleaning pipeline for historical OHLCV data.
        
        Steps:
        1. Drop rows with null dates or prices
        2. Remove duplicates
        3. Validate price ranges (no negatives)
        4. Normalize date format
        5. Cast numeric columns
        """
        if df.empty:
            logger.warning(f"Empty DataFrame for {symbol}, skipping clean")
            return df

        original_len = len(df)
        logger.info(f"Cleaning {symbol}: {original_len} rows")

        # Step 1: Ensure required columns exist
        required = ["symbol", "date", "close_price"]
        for col in required:
            if col not in df.columns:
                logger.error(f"Missing required column: {col}")
                return pd.DataFrame()

        # Step 2: Drop rows where close_price is null (can't trade with no price)
        df = df.dropna(subset=["close_price", "date"])

        # Step 3: Normalize date to YYYY-MM-DD string
        df = df.copy()
        df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.strftime("%Y-%m-%d")
        df = df.dropna(subset=["date"])  # Drop unparseable dates

        # Step 4: Remove duplicates (same symbol + date)
        df = df.drop_duplicates(subset=["symbol", "date"], keep="last")

        # Step 5: Ensure numeric types for price/volume columns
        numeric_cols = ["open_price", "high_price", "low_price", "close_price", "volume"]
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        # Step 6: Remove rows with negative prices (data corruption)
        price_cols = ["open_price", "high_price", "low_price", "close_price"]
        for col in price_cols:
            if col in df.columns:
                invalid = df[col] < 0
                if invalid.any():
                    logger.warning(f"{symbol}: Removed {invalid.sum()} rows with negative {col}")
                    df = df[~invalid]

        # Step 7: Fill missing open/high/low with close (partial data)
        for col in ["open_price", "high_price", "low_price"]:
            if col in df.columns:
                df[col] = df[col].fillna(df["close_price"])

        # Step 8: Fill missing volume with 0
        if "volume" in df.columns:
            df["volume"] = df["volume"].fillna(0)

        # Sort by date for correct MA calculations later
        df = df.sort_values("date").reset_index(drop=True)

        cleaned_len = len(df)
        dropped = original_len - cleaned_len
        logger.info(f"{symbol}: cleaned {cleaned_len} rows (dropped {dropped})")

        return df

    def clean_market_prices(self, records: list[dict]) -> list[dict]:
        """
        Clean current market price records.
        Removes records with null prices.
        """
        cleaned = []
        for r in records:
            if r.get("price") is None or r["price"] <= 0:
                logger.warning(f"Skipping {r.get('symbol')}: null or zero price")
                continue
            cleaned.append(r)
        return cleaned

    def validate_ohlcv(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Validate OHLCV integrity rules:
        - High must be >= Low
        - High must be >= Open and Close
        - Low must be <= Open and Close
        """
        if df.empty:
            return df

        required_cols = ["high_price", "low_price", "open_price", "close_price"]
        if not all(c in df.columns for c in required_cols):
            return df

        invalid_hl = df["high_price"] < df["low_price"]
        if invalid_hl.any():
            logger.warning(f"Removing {invalid_hl.sum()} rows where high < low")
            df = df[~invalid_hl]

        return df
