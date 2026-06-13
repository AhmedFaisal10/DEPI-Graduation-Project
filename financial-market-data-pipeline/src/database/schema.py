"""
schema.py - SQLite database schema definition
----------------------------------------------
Defines all tables using SQLAlchemy ORM-style metadata.
Also provides functions to create the database and tables.

WHY SQLAlchemy: Lets us write Python code instead of raw SQL
for table creation, while still being able to run raw SQL queries.
"""

from sqlalchemy import (
    create_engine, MetaData, Table, Column,
    Integer, Float, String, DateTime, Boolean, Text,
    UniqueConstraint, Index
)
from sqlalchemy.sql import func
from pathlib import Path


metadata = MetaData()

# ============================================================
# TABLE: assets
# Stores the master list of tracked assets (stocks + crypto)
# ============================================================
assets = Table(
    "assets", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("symbol", String(20), nullable=False, unique=True),
    Column("name", String(100)),
    Column("asset_type", String(20)),        # 'stock' or 'crypto'
    Column("currency", String(10), default="USD"),
    Column("is_active", Boolean, default=True),
    Column("created_at", DateTime, server_default=func.now()),
)

# ============================================================
# TABLE: market_prices
# Stores latest/current price snapshot per asset
# ============================================================
market_prices = Table(
    "market_prices", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("symbol", String(20), nullable=False),
    Column("price", Float),
    Column("open_price", Float),
    Column("high_price", Float),
    Column("low_price", Float),
    Column("volume", Float),
    Column("market_cap", Float),
    Column("price_change_24h", Float),
    Column("price_change_pct_24h", Float),
    Column("fetched_at", DateTime, server_default=func.now()),
    UniqueConstraint("symbol", "fetched_at", name="uq_market_prices_symbol_time"),
    Index("idx_market_prices_symbol", "symbol"),
    Index("idx_market_prices_fetched_at", "fetched_at"),
)

# ============================================================
# TABLE: historical_prices
# Stores OHLCV history (daily candles)
# ============================================================
historical_prices = Table(
    "historical_prices", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("symbol", String(20), nullable=False),
    Column("date", String(10), nullable=False),       # YYYY-MM-DD
    Column("open_price", Float),
    Column("high_price", Float),
    Column("low_price", Float),
    Column("close_price", Float),
    Column("volume", Float),
    Column("daily_return_pct", Float),                # Calculated field
    Column("moving_avg_7d", Float),                   # 7-day MA
    Column("moving_avg_30d", Float),                  # 30-day MA
    Column("volatility_7d", Float),                   # Rolling std dev
    Column("source", String(50)),                     # 'yahoo' or 'coingecko'
    Column("inserted_at", DateTime, server_default=func.now()),
    UniqueConstraint("symbol", "date", name="uq_historical_symbol_date"),
    Index("idx_historical_symbol", "symbol"),
    Index("idx_historical_date", "date"),
)

# ============================================================
# TABLE: ingestion_logs
# Tracks every API call made by the ingestion layer
# ============================================================
ingestion_logs = Table(
    "ingestion_logs", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("source", String(50)),             # e.g., 'yahoo_finance', 'coingecko'
    Column("symbol", String(20)),
    Column("status", String(20)),             # 'success' or 'failed'
    Column("records_fetched", Integer, default=0),
    Column("latency_ms", Float),              # API response time in ms
    Column("error_message", Text),
    Column("fetched_at", DateTime, server_default=func.now()),
)

# ============================================================
# TABLE: pipeline_runs
# Tracks each full pipeline execution
# ============================================================
pipeline_runs = Table(
    "pipeline_runs", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("run_id", String(50), unique=True),         # UUID string
    Column("status", String(20)),                       # 'running', 'success', 'failed'
    Column("started_at", DateTime),
    Column("finished_at", DateTime),
    Column("total_records", Integer, default=0),
    Column("errors", Text),
    Column("notes", Text),
)


def get_engine(db_path: Path):
    """Create SQLAlchemy engine for SQLite."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{db_path}", echo=False)
    return engine


def create_all_tables(engine):
    """Create all tables in the database if they don't exist."""
    metadata.create_all(engine)
    return True


def init_database(db_path: Path):
    """Full database initialization."""
    engine = get_engine(db_path)
    create_all_tables(engine)
    return engine
