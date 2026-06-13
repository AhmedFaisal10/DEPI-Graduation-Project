"""
db_manager.py - Database operations manager
--------------------------------------------
Handles all INSERT, SELECT, and UPSERT operations.
Acts as the single access point between pipeline logic and SQLite.

WHY: Separating DB logic from business logic keeps code clean
and makes it easy to swap databases later if needed.
"""

import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import text, select, insert, update
from sqlalchemy.exc import IntegrityError

from src.database.schema import (
    get_engine, create_all_tables,
    assets, market_prices, historical_prices,
    ingestion_logs, pipeline_runs
)
from src.utils.logger import get_logger

logger = get_logger(__name__)


class DBManager:
    """Manages all database read/write operations."""

    def __init__(self, db_path: Path):
        self.engine = get_engine(db_path)
        create_all_tables(self.engine)
        logger.info(f"Database initialized: {db_path}")

    # -------------------------------------------------------
    # ASSETS
    # -------------------------------------------------------
    def upsert_assets(self, asset_list: list[dict]):
        """Insert assets if they don't exist yet."""
        with self.engine.begin() as conn:
            for asset in asset_list:
                exists = conn.execute(
                    text("SELECT id FROM assets WHERE symbol = :symbol"),
                    {"symbol": asset["symbol"]}
                ).fetchone()
                if not exists:
                    conn.execute(assets.insert(), asset)
                    logger.debug(f"Inserted asset: {asset['symbol']}")

    # -------------------------------------------------------
    # MARKET PRICES (current snapshot)
    # -------------------------------------------------------
    def insert_market_prices(self, records: list[dict]):
        """Insert current price snapshots."""
        if not records:
            return 0
        with self.engine.begin() as conn:
            conn.execute(market_prices.insert(), records)
        logger.info(f"Inserted {len(records)} market price records")
        return len(records)

    # -------------------------------------------------------
    # HISTORICAL PRICES (OHLCV daily candles)
    # -------------------------------------------------------
    def upsert_historical_prices(self, df: pd.DataFrame) -> int:
        """
        Insert historical price rows. Skip duplicates (symbol + date).
        This is called UPSERT - insert if not exists, skip if duplicate.
        """
        if df.empty:
            return 0

        inserted = 0
        records = df.to_dict(orient="records")

        with self.engine.begin() as conn:
            for record in records:
                try:
                    conn.execute(historical_prices.insert(), record)
                    inserted += 1
                except IntegrityError:
                    # Duplicate (symbol, date) - skip silently
                    pass

        logger.info(f"Upserted {inserted}/{len(records)} historical price records")
        return inserted

    # -------------------------------------------------------
    # INGESTION LOGS
    # -------------------------------------------------------
    def log_ingestion(self, source: str, symbol: str, status: str,
                      records_fetched: int = 0, latency_ms: float = 0.0,
                      error_message: str = None):
        """Log every API call result."""
        with self.engine.begin() as conn:
            conn.execute(ingestion_logs.insert(), {
                "source": source,
                "symbol": symbol,
                "status": status,
                "records_fetched": records_fetched,
                "latency_ms": latency_ms,
                "error_message": error_message,
            })

    # -------------------------------------------------------
    # PIPELINE RUNS
    # -------------------------------------------------------
    def start_pipeline_run(self) -> str:
        """Register a pipeline run start. Returns run_id."""
        run_id = str(uuid.uuid4())[:8]
        with self.engine.begin() as conn:
            conn.execute(pipeline_runs.insert(), {
                "run_id": run_id,
                "status": "running",
                "started_at": datetime.now(),
            })
        logger.info(f"Pipeline run started: {run_id}")
        return run_id

    def finish_pipeline_run(self, run_id: str, status: str,
                             total_records: int = 0, errors: str = None):
        """Update pipeline run with final status."""
        with self.engine.begin() as conn:
            conn.execute(
                pipeline_runs.update()
                .where(pipeline_runs.c.run_id == run_id),
                {
                    "status": status,
                    "finished_at": datetime.now(),
                    "total_records": total_records,
                    "errors": errors,
                }
            )
        logger.info(f"Pipeline run {run_id} finished: {status}")

    # -------------------------------------------------------
    # ANALYTICS QUERIES (used by dashboard)
    # -------------------------------------------------------
    def get_historical_prices(self, symbol: str = None, days: int = 90) -> pd.DataFrame:
        """Fetch historical prices as a DataFrame."""
        query = """
            SELECT symbol, date, open_price, high_price, low_price,
                   close_price, volume, daily_return_pct,
                   moving_avg_7d, moving_avg_30d, volatility_7d
            FROM historical_prices
            WHERE date >= date('now', :days)
        """
        params = {"days": f"-{days} days"}
        if symbol:
            query += " AND symbol = :symbol"
            params["symbol"] = symbol
        query += " ORDER BY symbol, date"

        with self.engine.connect() as conn:
            return pd.read_sql(text(query), conn, params=params)

    def get_top_gainers(self, limit: int = 5) -> pd.DataFrame:
        """Top assets by 24h price change %."""
        query = """
            SELECT symbol, price, price_change_pct_24h, volume, fetched_at
            FROM market_prices
            WHERE fetched_at = (SELECT MAX(fetched_at) FROM market_prices mp2
                                WHERE mp2.symbol = market_prices.symbol)
              AND price_change_pct_24h IS NOT NULL
            ORDER BY price_change_pct_24h DESC
            LIMIT :limit
        """
        with self.engine.connect() as conn:
            return pd.read_sql(text(query), conn, params={"limit": limit})

    def get_top_losers(self, limit: int = 5) -> pd.DataFrame:
        """Top assets by 24h price drop %."""
        query = """
            SELECT symbol, price, price_change_pct_24h, volume, fetched_at
            FROM market_prices
            WHERE fetched_at = (SELECT MAX(fetched_at) FROM market_prices mp2
                                WHERE mp2.symbol = market_prices.symbol)
              AND price_change_pct_24h IS NOT NULL
            ORDER BY price_change_pct_24h ASC
            LIMIT :limit
        """
        with self.engine.connect() as conn:
            return pd.read_sql(text(query), conn, params={"limit": limit})

    def get_pipeline_runs(self, limit: int = 20) -> pd.DataFrame:
        """Fetch recent pipeline run logs."""
        query = """
            SELECT run_id, status, started_at, finished_at,
                   total_records, errors
            FROM pipeline_runs
            ORDER BY started_at DESC
            LIMIT :limit
        """
        with self.engine.connect() as conn:
            return pd.read_sql(text(query), conn, params={"limit": limit})

    def get_ingestion_logs(self, limit: int = 50) -> pd.DataFrame:
        """Fetch recent API ingestion logs."""
        query = """
            SELECT source, symbol, status, records_fetched,
                   latency_ms, error_message, fetched_at
            FROM ingestion_logs
            ORDER BY fetched_at DESC
            LIMIT :limit
        """
        with self.engine.connect() as conn:
            return pd.read_sql(text(query), conn, params={"limit": limit})

    def get_volatility_ranking(self) -> pd.DataFrame:
        """Rank assets by 7-day volatility."""
        query = """
            SELECT symbol,
                   AVG(volatility_7d) as avg_volatility,
                   AVG(daily_return_pct) as avg_daily_return
            FROM historical_prices
            WHERE date >= date('now', '-30 days')
              AND volatility_7d IS NOT NULL
            GROUP BY symbol
            ORDER BY avg_volatility DESC
        """
        with self.engine.connect() as conn:
            return pd.read_sql(text(query), conn)
