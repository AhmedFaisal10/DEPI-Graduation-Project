"""
transformer.py - Analytics feature engineering
------------------------------------------------
Takes clean OHLCV DataFrames and adds analytics columns:

- daily_return_pct:  % change from previous close
- moving_avg_7d:     7-day rolling average of close price
- moving_avg_30d:    30-day rolling average of close price
- volatility_7d:     7-day rolling standard deviation of returns

WHY these features:
- Moving averages show trend direction
- Volatility measures risk
- Daily return is the core trading metric
These are standard in any financial analytics system.
"""

import pandas as pd
import numpy as np
from src.utils.logger import get_logger

logger = get_logger(__name__)


class DataTransformer:
    """Adds analytics-ready columns to cleaned financial DataFrames."""

    def transform_historical_prices(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Full transformation pipeline for historical OHLCV data.
        Must be called AFTER cleaning (sorted by date, no nulls).
        
        Args:
            df: Cleaned DataFrame with columns: symbol, date, close_price, volume
        
        Returns:
            DataFrame with added analytics columns
        """
        if df.empty:
            return df

        results = []

        # Process each symbol separately (moving averages are per-symbol)
        for symbol, group in df.groupby("symbol"):
            logger.info(f"Transforming: {symbol} ({len(group)} rows)")
            group = group.sort_values("date").copy()

            # --- Daily return % ---
            # Formula: (close_today - close_yesterday) / close_yesterday * 100
            group["daily_return_pct"] = group["close_price"].pct_change() * 100

            # --- 7-day moving average ---
            # min_periods=1 means: calculate even if < 7 rows exist (start of history)
            group["moving_avg_7d"] = (
                group["close_price"].rolling(window=7, min_periods=1).mean()
            )

            # --- 30-day moving average ---
            group["moving_avg_30d"] = (
                group["close_price"].rolling(window=30, min_periods=1).mean()
            )

            # --- 7-day volatility (annualized standard deviation of returns) ---
            # WHY: Volatility = std dev of daily returns × sqrt(252)
            # 252 = trading days in a year (annualization factor)
            group["volatility_7d"] = (
                group["daily_return_pct"]
                .rolling(window=7, min_periods=2)
                .std()
            )

            # Round analytics columns to 4 decimal places for clean storage
            for col in ["daily_return_pct", "moving_avg_7d", "moving_avg_30d", "volatility_7d"]:
                group[col] = group[col].round(4)

            results.append(group)

        if results:
            final_df = pd.concat(results, ignore_index=True)
            logger.info(f"Transformation complete: {len(final_df)} rows total")
            return final_df

        return df

    def add_volume_trend(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Add a 7-day rolling average of volume.
        Useful for detecting unusual trading activity.
        """
        if "volume" not in df.columns or df.empty:
            return df

        results = []
        for symbol, group in df.groupby("symbol"):
            group = group.sort_values("date").copy()
            group["volume_avg_7d"] = (
                group["volume"].rolling(window=7, min_periods=1).mean().round(0)
            )
            results.append(group)

        return pd.concat(results, ignore_index=True) if results else df
