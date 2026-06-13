-- ============================================================
-- analytics_queries.sql - Useful ad-hoc analytics queries
-- ============================================================
-- Use these directly in SQLite browser or Python for analysis.
-- ============================================================

-- Query 1: Price trend for a specific symbol
SELECT date, close_price, moving_avg_7d, moving_avg_30d, daily_return_pct
FROM historical_prices
WHERE symbol = 'AAPL'
  AND date >= date('now', '-30 days')
ORDER BY date;

-- Query 2: Best performing day for each asset
SELECT
    symbol,
    date,
    daily_return_pct,
    close_price
FROM historical_prices
WHERE daily_return_pct = (
    SELECT MAX(daily_return_pct)
    FROM historical_prices hp2
    WHERE hp2.symbol = historical_prices.symbol
)
ORDER BY daily_return_pct DESC;

-- Query 3: Correlation between volume and price change
SELECT
    symbol,
    ROUND(AVG(CASE WHEN volume > (SELECT AVG(volume) FROM historical_prices hp2
                                  WHERE hp2.symbol = historical_prices.symbol)
               THEN daily_return_pct END), 4) AS avg_return_high_volume,
    ROUND(AVG(CASE WHEN volume <= (SELECT AVG(volume) FROM historical_prices hp2
                                   WHERE hp2.symbol = historical_prices.symbol)
               THEN daily_return_pct END), 4) AS avg_return_low_volume
FROM historical_prices
WHERE date >= date('now', '-90 days')
GROUP BY symbol;

-- Query 4: Weekly return summary
SELECT
    symbol,
    strftime('%Y-W%W', date) AS week,
    ROUND(SUM(daily_return_pct), 4) AS weekly_return_pct,
    ROUND(AVG(volume), 0) AS avg_weekly_volume
FROM historical_prices
WHERE date >= date('now', '-60 days')
GROUP BY symbol, week
ORDER BY symbol, week;

-- Query 5: Biggest single-day moves (for any asset)
SELECT
    symbol,
    date,
    ROUND(daily_return_pct, 2) AS daily_return_pct,
    close_price
FROM historical_prices
WHERE ABS(daily_return_pct) > 3
ORDER BY ABS(daily_return_pct) DESC
LIMIT 20;

-- Query 6: Compare crypto vs stock volatility
SELECT
    a.asset_type,
    ROUND(AVG(hp.volatility_7d), 4) AS avg_volatility
FROM historical_prices hp
JOIN assets a ON a.symbol = hp.symbol
WHERE hp.date >= date('now', '-30 days')
  AND hp.volatility_7d IS NOT NULL
GROUP BY a.asset_type;
