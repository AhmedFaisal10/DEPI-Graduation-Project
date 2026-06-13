"""
run_pipeline.py - Main ETL pipeline entry point
-------------------------------------------------
This is the script you run manually or schedule with Windows Task Scheduler.

Pipeline flow:
  1. Initialize database
  2. Start run tracking
  3. Ingest stock data (Yahoo Finance)
  4. Ingest crypto data (CoinGecko)
  5. Clean all data
  6. Transform (add analytics columns)
  7. Load into SQLite
  8. Log all results
  9. Health check
  10. Finish

WHY one entry point: Easy to schedule, debug, and monitor.
One command = full pipeline execution.
"""

import sys
import traceback
from datetime import datetime
from pathlib import Path

# Add project root to sys.path so imports work from anywhere
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.utils.config import config
from src.utils.logger import get_logger
from src.database.db_manager import DBManager
from src.ingestion.yahoo_client import YahooFinanceClient
from src.ingestion.coingecko_client import CoinGeckoClient
from src.transformation.cleaner import DataCleaner
from src.transformation.transformer import DataTransformer
from src.monitoring.health_check import PipelineHealthChecker

logger = get_logger(__name__)


def run_pipeline():
    """
    Full ETL pipeline execution.
    Returns True on success, False on failure.
    """
    logger.info("=" * 60)
    logger.info("FINANCIAL MARKET DATA PIPELINE — STARTING")
    logger.info(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)

    # Ensure all directories exist
    config.ensure_dirs()

    # Initialize components
    db = DBManager(config.DATABASE_PATH)
    cleaner = DataCleaner()
    transformer = DataTransformer()

    # Start pipeline run tracking
    run_id = db.start_pipeline_run()
    total_records = 0
    errors = []

    # -------------------------------------------------------
    # STAGE 1: Seed asset master list
    # -------------------------------------------------------
    logger.info("[Stage 1] Seeding asset master list...")
    asset_list = []
    for symbol in config.STOCK_SYMBOLS:
        asset_list.append({"symbol": symbol, "name": symbol, "asset_type": "stock", "currency": "USD"})
    for coin_id in config.CRYPTO_SYMBOLS:
        symbol = coin_id.upper() + "-USD"
        asset_list.append({"symbol": symbol, "name": coin_id.title(), "asset_type": "crypto", "currency": "USD"})
    db.upsert_assets(asset_list)

    # -------------------------------------------------------
    # STAGE 2: Ingest stock data from Yahoo Finance
    # -------------------------------------------------------
    logger.info("[Stage 2] Ingesting stock data from Yahoo Finance...")
    try:
        yahoo = YahooFinanceClient()
        stock_market_records, stock_history_results = yahoo.fetch_all_stocks()

        # Log each stock ingestion
        for symbol in config.STOCK_SYMBOLS:
            found = next((r for r in stock_market_records if r["symbol"] == symbol), None)
            db.log_ingestion(
                source="yahoo_finance",
                symbol=symbol,
                status="success" if found else "failed",
                records_fetched=1 if found else 0,
            )

        # Insert current market prices
        if stock_market_records:
            cleaned_market = cleaner.clean_market_prices(stock_market_records)
            db.insert_market_prices(cleaned_market)
            total_records += len(cleaned_market)

        # Process historical data for each stock
        for symbol, raw_df, latency in stock_history_results:
            clean_df = cleaner.clean_historical_prices(raw_df, symbol)
            if not clean_df.empty:
                transformed_df = transformer.transform_historical_prices(clean_df)
                inserted = db.upsert_historical_prices(transformed_df)
                total_records += inserted
                db.log_ingestion("yahoo_finance", symbol, "success", inserted, latency)

    except Exception as e:
        msg = f"Yahoo Finance ingestion failed: {e}"
        logger.error(msg)
        errors.append(msg)
        traceback.print_exc()

    # -------------------------------------------------------
    # STAGE 3: Ingest crypto data from CoinGecko
    # -------------------------------------------------------
    logger.info("[Stage 3] Ingesting crypto data from CoinGecko...")
    try:
        gecko = CoinGeckoClient()
        crypto_market_records, crypto_history_results = gecko.fetch_all_cryptos()

        # Insert current crypto prices
        if crypto_market_records:
            cleaned_crypto = cleaner.clean_market_prices(crypto_market_records)
            db.insert_market_prices(cleaned_crypto)
            total_records += len(cleaned_crypto)

        # Process historical crypto data
        for symbol, raw_df, latency in crypto_history_results:
            clean_df = cleaner.clean_historical_prices(raw_df, symbol)
            if not clean_df.empty:
                transformed_df = transformer.transform_historical_prices(clean_df)
                inserted = db.upsert_historical_prices(transformed_df)
                total_records += inserted
                db.log_ingestion("coingecko", symbol, "success", inserted, latency)

    except Exception as e:
        msg = f"CoinGecko ingestion failed: {e}"
        logger.error(msg)
        errors.append(msg)
        traceback.print_exc()

    # -------------------------------------------------------
    # STAGE 4: Health check
    # -------------------------------------------------------
    logger.info("[Stage 4] Running health check...")
    try:
        checker = PipelineHealthChecker(db)
        health = checker.full_health_report()
        logger.info(f"Health status: {health['overall_status'].upper()}")
    except Exception as e:
        logger.warning(f"Health check failed: {e}")

    # -------------------------------------------------------
    # STAGE 5: Finish
    # -------------------------------------------------------
    final_status = "failed" if errors and total_records == 0 else "success"
    if errors and total_records > 0:
        final_status = "partial"

    db.finish_pipeline_run(
        run_id=run_id,
        status=final_status,
        total_records=total_records,
        errors="; ".join(errors) if errors else None
    )

    logger.info("=" * 60)
    logger.info(f"PIPELINE COMPLETE | Status: {final_status.upper()}")
    logger.info(f"Total records processed: {total_records}")
    if errors:
        logger.warning(f"Errors encountered: {len(errors)}")
    logger.info("=" * 60)

    return final_status != "failed"


if __name__ == "__main__":
    success = run_pipeline()
    sys.exit(0 if success else 1)
