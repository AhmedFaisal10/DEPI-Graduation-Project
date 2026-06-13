"""
test_transformer.py - Unit tests for data transformation
----------------------------------------------------------
Tests analytics feature engineering logic.
"""

import pytest
import pandas as pd
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.transformation.transformer import DataTransformer


@pytest.fixture
def transformer():
    return DataTransformer()


@pytest.fixture
def sample_df():
    """10 rows of AAPL daily data for MA testing."""
    prices = [150, 151, 149, 153, 155, 152, 157, 160, 158, 162]
    return pd.DataFrame({
        "symbol": ["AAPL"] * 10,
        "date": [f"2024-01-{i+1:02d}" for i in range(10)],
        "open_price": [p - 1 for p in prices],
        "high_price": [p + 2 for p in prices],
        "low_price": [p - 2 for p in prices],
        "close_price": prices,
        "volume": [1000000] * 10,
        "source": ["yahoo"] * 10,
    })


class TestDataTransformer:

    def test_transform_adds_daily_return(self, transformer, sample_df):
        result = transformer.transform_historical_prices(sample_df)
        assert "daily_return_pct" in result.columns

    def test_transform_adds_moving_avg_7d(self, transformer, sample_df):
        result = transformer.transform_historical_prices(sample_df)
        assert "moving_avg_7d" in result.columns

    def test_transform_adds_moving_avg_30d(self, transformer, sample_df):
        result = transformer.transform_historical_prices(sample_df)
        assert "moving_avg_30d" in result.columns

    def test_transform_adds_volatility(self, transformer, sample_df):
        result = transformer.transform_historical_prices(sample_df)
        assert "volatility_7d" in result.columns

    def test_daily_return_correct_calculation(self, transformer, sample_df):
        result = transformer.transform_historical_prices(sample_df)
        # Row 1: (151 - 150) / 150 * 100 = 0.6667%
        expected = round((151 - 150) / 150 * 100, 4)
        actual = round(result.iloc[1]["daily_return_pct"], 4)
        assert abs(actual - expected) < 0.01

    def test_moving_avg_7d_uses_rolling_window(self, transformer, sample_df):
        result = transformer.transform_historical_prices(sample_df)
        # 7th row MA should be average of first 7 prices
        expected_7d_ma = sum([150, 151, 149, 153, 155, 152, 157]) / 7
        actual = result.iloc[6]["moving_avg_7d"]
        assert abs(actual - expected_7d_ma) < 0.01

    def test_first_row_daily_return_is_null(self, transformer, sample_df):
        result = transformer.transform_historical_prices(sample_df)
        import math
        assert result.iloc[0]["daily_return_pct"] is None or \
               math.isnan(result.iloc[0]["daily_return_pct"])

    def test_empty_df_returns_empty(self, transformer):
        result = transformer.transform_historical_prices(pd.DataFrame())
        assert result.empty

    def test_multiple_symbols_processed_independently(self, transformer, sample_df):
        """MA and returns should be calculated per symbol, not mixed."""
        tsla_df = sample_df.copy()
        tsla_df["symbol"] = "TSLA"
        tsla_df["close_price"] = [500 + i * 10 for i in range(10)]

        combined = pd.concat([sample_df, tsla_df], ignore_index=True)
        result = transformer.transform_historical_prices(combined)

        aapl_rows = result[result["symbol"] == "AAPL"]
        tsla_rows = result[result["symbol"] == "TSLA"]

        assert len(aapl_rows) == 10
        assert len(tsla_rows) == 10

        # AAPL and TSLA moving averages should differ
        assert aapl_rows.iloc[6]["moving_avg_7d"] != tsla_rows.iloc[6]["moving_avg_7d"]
