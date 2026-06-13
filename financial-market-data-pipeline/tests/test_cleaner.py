"""
test_cleaner.py - Unit tests for data cleaning module
-------------------------------------------------------
Run with: pytest tests/ -v
"""

import pytest
import pandas as pd
import numpy as np
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.transformation.cleaner import DataCleaner


@pytest.fixture
def cleaner():
    return DataCleaner()


@pytest.fixture
def valid_df():
    """Sample valid OHLCV DataFrame."""
    return pd.DataFrame({
        "symbol": ["AAPL"] * 5,
        "date": ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"],
        "open_price": [150.0, 151.0, 152.0, 153.0, 154.0],
        "high_price": [155.0, 156.0, 157.0, 158.0, 159.0],
        "low_price": [148.0, 149.0, 150.0, 151.0, 152.0],
        "close_price": [152.0, 153.0, 154.0, 155.0, 156.0],
        "volume": [1000000, 1100000, 1200000, 900000, 1050000],
        "source": ["yahoo"] * 5,
    })


class TestDataCleaner:

    def test_clean_valid_df_returns_same_length(self, cleaner, valid_df):
        result = cleaner.clean_historical_prices(valid_df, "AAPL")
        assert len(result) == len(valid_df)

    def test_clean_removes_null_close_price(self, cleaner, valid_df):
        valid_df.loc[2, "close_price"] = None
        result = cleaner.clean_historical_prices(valid_df, "AAPL")
        assert len(result) == len(valid_df) - 1

    def test_clean_removes_duplicate_dates(self, cleaner, valid_df):
        # Add a duplicate date
        dup = valid_df.iloc[0:1].copy()
        df_with_dup = pd.concat([valid_df, dup], ignore_index=True)
        result = cleaner.clean_historical_prices(df_with_dup, "AAPL")
        assert len(result) == len(valid_df)

    def test_clean_removes_negative_prices(self, cleaner, valid_df):
        valid_df.loc[1, "close_price"] = -50.0
        result = cleaner.clean_historical_prices(valid_df, "AAPL")
        assert all(result["close_price"] >= 0)

    def test_clean_fills_null_volume_with_zero(self, cleaner, valid_df):
        valid_df.loc[0, "volume"] = None
        result = cleaner.clean_historical_prices(valid_df, "AAPL")
        assert result["volume"].isnull().sum() == 0

    def test_clean_empty_df_returns_empty(self, cleaner):
        result = cleaner.clean_historical_prices(pd.DataFrame(), "AAPL")
        assert result.empty

    def test_clean_normalizes_date_format(self, cleaner, valid_df):
        # Use non-standard date formats
        valid_df["date"] = ["01/01/2024", "02/01/2024", "03/01/2024", "04/01/2024", "05/01/2024"]
        result = cleaner.clean_historical_prices(valid_df, "AAPL")
        # Should be normalized to YYYY-MM-DD
        import re
        for date in result["date"]:
            assert re.match(r"\d{4}-\d{2}-\d{2}", date)

    def test_clean_market_prices_removes_null_price(self, cleaner):
        records = [
            {"symbol": "AAPL", "price": 150.0},
            {"symbol": "TSLA", "price": None},
            {"symbol": "BTC-USD", "price": 0},
        ]
        result = cleaner.clean_market_prices(records)
        assert len(result) == 1
        assert result[0]["symbol"] == "AAPL"

    def test_validate_ohlcv_removes_high_less_than_low(self, cleaner, valid_df):
        valid_df.loc[2, "high_price"] = 100.0  # High < Low (invalid)
        valid_df.loc[2, "low_price"] = 200.0
        result = cleaner.validate_ohlcv(valid_df)
        assert len(result) == len(valid_df) - 1
