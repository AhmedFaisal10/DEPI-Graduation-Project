"""
coingecko_client.py - CoinGecko crypto data ingestion
-------------------------------------------------------
Fetches cryptocurrency prices and history using CoinGecko's
free public API. No API key required for basic endpoints.

WHY CoinGecko: Best free crypto API with OHLCV history,
market cap, and 24h change data. No signup needed.
"""

import time
import json
import requests
from datetime import datetime
from pathlib import Path

import pandas as pd

from src.utils.logger import get_logger
from src.utils.config import config

logger = get_logger(__name__)

COINGECKO_BASE = "https://api.coingecko.com/api/v3"


class CoinGeckoClient:
    """Fetches crypto market data from CoinGecko API."""

    def __init__(self):
        self.source = "coingecko"
        self.raw_path = config.RAW_DATA_PATH / "coingecko"
        self.raw_path.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})

    def _get(self, endpoint: str, params: dict = None, retries: int = None) -> dict | None:
        """
        Generic GET request with retry logic.
        
        WHY retry: Free APIs have rate limits. Retrying on failure
        makes the pipeline resilient without crashing.
        """
        if retries is None:
            retries = config.MAX_RETRIES

        url = f"{COINGECKO_BASE}{endpoint}"

        for attempt in range(1, retries + 1):
            try:
                start_time = time.time()
                response = self.session.get(url, params=params, timeout=config.REQUEST_TIMEOUT)
                latency_ms = (time.time() - start_time) * 1000

                if response.status_code == 200:
                    return response.json(), latency_ms

                elif response.status_code == 429:
                    logger.warning(f"Rate limited by CoinGecko. Waiting {config.RETRY_DELAY}s...")
                    time.sleep(config.RETRY_DELAY * attempt)

                else:
                    logger.error(f"HTTP {response.status_code} for {url}")
                    return None, 0

            except requests.exceptions.Timeout:
                logger.warning(f"Timeout on attempt {attempt}/{retries} for {url}")
                time.sleep(config.RETRY_DELAY)

            except requests.exceptions.ConnectionError as e:
                logger.error(f"Connection error: {e}")
                time.sleep(config.RETRY_DELAY)

        logger.error(f"All {retries} attempts failed for {url}")
        return None, 0

    def fetch_current_prices(self) -> tuple[list[dict], float]:
        """
        Fetch current price for all configured crypto symbols in one call.
        CoinGecko supports fetching multiple coins at once - efficient!
        """
        ids = ",".join(config.CRYPTO_SYMBOLS)
        logger.info(f"Fetching current prices for: {ids}")

        data, latency = self._get(
            "/coins/markets",
            params={
                "vs_currency": "usd",
                "ids": ids,
                "order": "market_cap_desc",
                "per_page": 50,
                "sparkline": False,
                "price_change_percentage": "24h",
            }
        )

        if not data:
            return [], 0

        # Save raw
        self._save_raw("batch", data, "current_prices")

        records = []
        for coin in data:
            records.append({
                "symbol": coin["symbol"].upper() + "-USD",
                "price": coin.get("current_price"),
                "open_price": None,
                "high_price": coin.get("high_24h"),
                "low_price": coin.get("low_24h"),
                "volume": coin.get("total_volume"),
                "market_cap": coin.get("market_cap"),
                "price_change_24h": coin.get("price_change_24h"),
                "price_change_pct_24h": coin.get("price_change_percentage_24h"),
                "fetched_at": datetime.now(),
            })
            logger.info(f"{coin['symbol'].upper()}: ${coin.get('current_price')}")

        return records, latency

    def fetch_historical(self, coin_id: str, days: int = 90) -> tuple[pd.DataFrame, float]:
        """
        Fetch daily OHLCV history for a single coin.
        CoinGecko returns OHLC data at daily intervals for >90 days.
        
        Args:
            coin_id: CoinGecko coin ID (e.g., 'bitcoin', 'ethereum')
            days: Number of days of history
        """
        logger.info(f"Fetching {days}-day history for: {coin_id}")

        data, latency = self._get(
            f"/coins/{coin_id}/ohlc",
            params={"vs_currency": "usd", "days": days}
        )

        if not data:
            return pd.DataFrame(), 0

        self._save_raw(coin_id, data, "ohlc_history")

        # CoinGecko OHLC returns: [timestamp_ms, open, high, low, close]
        df = pd.DataFrame(data, columns=["timestamp_ms", "open_price", "high_price", "low_price", "close_price"])
        df["date"] = pd.to_datetime(df["timestamp_ms"], unit="ms").dt.strftime("%Y-%m-%d")
        df["symbol"] = coin_id.upper() + "-USD"
        df["volume"] = None  # OHLC endpoint doesn't include volume
        df["source"] = self.source

        df = df.drop(columns=["timestamp_ms"])
        df = df.drop_duplicates(subset=["symbol", "date"])

        logger.info(f"{coin_id}: {len(df)} OHLC rows | latency={latency:.0f}ms")
        return df, latency

    def fetch_all_cryptos(self) -> tuple[list[dict], list[tuple]]:
        """Fetch current prices and history for all configured cryptos."""
        market_records, batch_latency = self.fetch_current_prices()
        time.sleep(2)  # Respect rate limit between batch calls

        history_results = []
        for coin_id in config.CRYPTO_SYMBOLS:
            df, latency = self.fetch_historical(coin_id, config.HISTORY_DAYS)
            if not df.empty:
                history_results.append((coin_id.upper() + "-USD", df, latency))
            time.sleep(1.5)  # CoinGecko free tier: ~10-30 req/min

        return market_records, history_results

    def _save_raw(self, identifier: str, data, data_type: str):
        """Save raw response as timestamped JSON."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{identifier}_{data_type}_{timestamp}.json"
        filepath = self.raw_path / filename

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)

        logger.debug(f"Raw saved: {filepath}")
