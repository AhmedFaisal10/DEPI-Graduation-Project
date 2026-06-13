"""
yahoo_client.py - Stock data ingestion via Alpha Vantage
---------------------------------------------------------
Yahoo Finance blocked automated requests in many regions.
Alpha Vantage provides the same OHLCV data for free.
Free tier: 25 requests/day — enough for 4 stocks + history.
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

AV_BASE = "https://www.alphavantage.co/query"


class YahooFinanceClient:
    """
    Renamed kept as YahooFinanceClient so run_pipeline.py
    needs zero changes. Internally uses Alpha Vantage.
    """

    def __init__(self):
        self.source = "alpha_vantage"
        self.api_key = config.ALPHA_VANTAGE_API_KEY
        self.raw_path = config.RAW_DATA_PATH / "stocks"
        self.raw_path.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()

    def fetch_ticker_info(self, symbol: str):
        """Fetch latest quote for a stock symbol."""
        logger.info(f"Fetching current data: {symbol}")
        start_time = time.time()
        try:
            resp = self.session.get(AV_BASE, params={
                "function": "GLOBAL_QUOTE",
                "symbol": symbol,
                "apikey": self.api_key,
            }, timeout=30)
            latency_ms = (time.time() - start_time) * 1000
            data = resp.json().get("Global Quote", {})

            if not data or not data.get("05. price"):
                logger.warning(f"{symbol}: no quote data returned")
                return None, 0

            price = float(data.get("05. price", 0))
            result = {
                "symbol": symbol,
                "price": price,
                "open_price": float(data.get("02. open", 0)),
                "high_price": float(data.get("03. high", 0)),
                "low_price": float(data.get("04. low", 0)),
                "volume": float(data.get("06. volume", 0)),
                "market_cap": None,
                "price_change_24h": float(data.get("09. change", 0)),
                "price_change_pct_24h": float(
                    data.get("10. change percent", "0%").replace("%", "")
                ),
                "fetched_at": datetime.now(),
            }
            self._save_raw(symbol, data, "quote")
            logger.info(f"{symbol}: ${price} | latency={latency_ms:.0f}ms")
            return result, latency_ms

        except Exception as e:
            logger.error(f"Failed to fetch {symbol}: {e}")
            return None, 0

    def fetch_historical(self, symbol: str, days: int = 90):
        """Fetch daily OHLCV history via Alpha Vantage TIME_SERIES_DAILY."""
        logger.info(f"Fetching history: {symbol}")
        start_time = time.time()
        try:
            # compact = last 100 days, full = last 20 years
            output_size = "compact" if days <= 100 else "full"
            resp = self.session.get(AV_BASE, params={
                "function": "TIME_SERIES_DAILY",
                "symbol": symbol,
                "outputsize": output_size,
                "apikey": self.api_key,
            }, timeout=30)
            latency_ms = (time.time() - start_time) * 1000

            raw = resp.json()

            # Alpha Vantage rate limit message
            if "Note" in raw or "Information" in raw:
                msg = raw.get("Note") or raw.get("Information")
                logger.warning(f"Alpha Vantage limit: {msg}")
                return pd.DataFrame(), 0

            ts = raw.get("Time Series (Daily)", {})
            if not ts:
                logger.warning(f"{symbol}: no time series data")
                return pd.DataFrame(), 0

            rows = []
            for date_str, values in ts.items():
                rows.append({
                    "date": date_str,
                    "open_price": float(values["1. open"]),
                    "high_price": float(values["2. high"]),
                    "low_price": float(values["3. low"]),
                    "close_price": float(values["4. close"]),
                    "volume": float(values["5. volume"]),
                })

            df = pd.DataFrame(rows)
            df["symbol"] = symbol
            df["source"] = self.source
            df = df.sort_values("date").tail(days).reset_index(drop=True)

            self._save_raw(symbol, rows, "historical")
            logger.info(f"{symbol}: {len(df)} rows | latency={latency_ms:.0f}ms")
            return df, latency_ms

        except Exception as e:
            logger.error(f"Failed history for {symbol}: {e}")
            return pd.DataFrame(), 0

    def _save_raw(self, symbol: str, data, data_type: str):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = self.raw_path / f"{symbol}_{data_type}_{timestamp}.json"
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)

    def fetch_all_stocks(self):
        market_records = []
        history_results = []

        for symbol in config.STOCK_SYMBOLS:
            record, latency = self.fetch_ticker_info(symbol)
            if record:
                market_records.append(record)

            # Alpha Vantage free tier: max 25 req/day, ~5 req/min
            # Wait 15s between symbols to stay safe
            time.sleep(15)

            df, hist_latency = self.fetch_historical(symbol, config.HISTORY_DAYS)
            if not df.empty:
                history_results.append((symbol, df, hist_latency))

            time.sleep(15)

        return market_records, history_results