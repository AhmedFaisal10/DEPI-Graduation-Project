"""
test_database.py - Unit tests for database operations
-------------------------------------------------------
Uses an in-memory SQLite DB so tests don't touch real data.
"""

import pytest
import pandas as pd
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.database.db_manager import DBManager


@pytest.fixture
def db(tmp_path):
    """Create a fresh in-memory test database."""
    db_path = tmp_path / "test.db"
    return DBManager(db_path)


@pytest.fixture
def sample_historical_df():
    return pd.DataFrame({
        "symbol": ["AAPL", "AAPL", "TSLA"],
        "date": ["2024-01-01", "2024-01-02", "2024-01-01"],
        "open_price": [150.0, 151.0, 200.0],
        "high_price": [155.0, 156.0, 210.0],
        "low_price": [148.0, 149.0, 195.0],
        "close_price": [152.0, 153.0, 205.0],
        "volume": [1000000, 1100000, 800000],
        "daily_return_pct": [None, 0.66, 1.0],
        "moving_avg_7d": [152.0, 152.5, 205.0],
        "moving_avg_30d": [152.0, 152.5, 205.0],
        "volatility_7d": [None, 0.5, 0.8],
        "source": ["yahoo", "yahoo", "yahoo"],
    })


class TestDBManager:

    def test_db_creates_tables(self, db):
        """Tables should be created automatically."""
        from sqlalchemy import text
        with db.engine.connect() as conn:
            tables = conn.execute(
                text("SELECT name FROM sqlite_master WHERE type='table'")
            ).fetchall()
        table_names = [t[0] for t in tables]
        assert "assets" in table_names
        assert "market_prices" in table_names
        assert "historical_prices" in table_names

    def test_upsert_assets(self, db):
        assets = [
            {"symbol": "AAPL", "name": "Apple", "asset_type": "stock", "currency": "USD"},
        ]
        db.upsert_assets(assets)
        # Second insert should not raise
        db.upsert_assets(assets)

    def test_insert_market_prices(self, db):
        records = [
            {"symbol": "AAPL", "price": 150.0, "open_price": 149.0,
            "high_price": 152.0, "low_price": 148.0, "volume": 1000000,
            "market_cap": None, "price_change_24h": 1.0,
            "price_change_pct_24h": 0.67, "fetched_at": datetime(2024, 1, 1, 10, 0, 0)},
        ]
        count = db.insert_market_prices(records)
        assert count == 1

    def test_upsert_historical_prices(self, db, sample_historical_df):
        inserted = db.upsert_historical_prices(sample_historical_df)
        assert inserted == 3

    def test_upsert_skips_duplicates(self, db, sample_historical_df):
        first = db.upsert_historical_prices(sample_historical_df)
        second = db.upsert_historical_prices(sample_historical_df)
        assert first == 3
        assert second == 0  # All duplicates, nothing inserted

    def test_pipeline_run_tracking(self, db):
        run_id = db.start_pipeline_run()
        assert isinstance(run_id, str)
        assert len(run_id) > 0

        db.finish_pipeline_run(run_id, "success", total_records=100)

        runs = db.get_pipeline_runs()
        assert not runs.empty
        assert runs.iloc[0]["run_id"] == run_id

    def test_log_ingestion(self, db):
        db.log_ingestion("yahoo_finance", "AAPL", "success", 90, 250.0)
        logs = db.get_ingestion_logs()
        assert not logs.empty
        assert logs.iloc[0]["source"] == "yahoo_finance"

    def test_get_historical_prices_returns_df(self, db, sample_historical_df):
        db.upsert_historical_prices(sample_historical_df)
        result = db.get_historical_prices()
        assert isinstance(result, pd.DataFrame)
