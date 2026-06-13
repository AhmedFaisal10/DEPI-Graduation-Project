-- ============================================================
-- create_views.sql - Analytics SQL Layer
-- ============================================================
-- These views sit on top of the historical_prices and
-- market_prices tables to provide ready-to-use analytics.
--
-- WHY views: Views are saved queries. The dashboard and
-- analysts can query them without rewriting complex SQL.
-- ============================================================

-- View 1: Latest price for each asset
CREATE VIEW IF NOT EXISTS vw_latest_prices AS
SELECT
    mp.symbol,
    mp.price,
    mp.open_price,
    mp.high_price,
    mp.low_price,
    mp.volume,
    mp.market_cap,
    mp.price_change_24h,
    mp.price_change_pct_24h,
    mp.fetched_at,
    a.asset_type,
    a.name
FROM market_prices mp
LEFT JOIN assets a ON a.symbol = mp.symbol
WHERE mp.fetched_at = (
    SELECT MAX(mp2.fetched_at)
    FROM market_prices mp2
    WHERE mp2.symbol = mp.symbol
);

-- View 2: Top 10 gainers (24h)
CREATE VIEW IF NOT EXISTS vw_top_gainers AS
SELECT
    symbol,
    price,
    price_change_pct_24h,
    price_change_24h,
    volume
FROM vw_latest_prices
WHERE price_change_pct_24h IS NOT NULL
ORDER BY price_change_pct_24h DESC
LIMIT 10;

-- View 3: Top 10 losers (24h)
CREATE VIEW IF NOT EXISTS vw_top_losers AS
SELECT
    symbol,
    price,
    price_change_pct_24h,
    price_change_24h,
    volume
FROM vw_latest_prices
WHERE price_change_pct_24h IS NOT NULL
ORDER BY price_change_pct_24h ASC
LIMIT 10;

-- View 4: 7-day moving average per symbol
CREATE VIEW IF NOT EXISTS vw_moving_averages AS
SELECT
    symbol,
    date,
    close_price,
    moving_avg_7d,
    moving_avg_30d,
    daily_return_pct
FROM historical_prices
WHERE date >= date('now', '-90 days')
ORDER BY symbol, date;

-- View 5: Volatility ranking
CREATE VIEW IF NOT EXISTS vw_volatility_ranking AS
SELECT
    symbol,
    ROUND(AVG(volatility_7d), 4)     AS avg_volatility_7d,
    ROUND(AVG(daily_return_pct), 4)  AS avg_daily_return_pct,
    ROUND(MAX(high_price), 2)        AS period_high,
    ROUND(MIN(low_price), 2)         AS period_low,
    COUNT(*)                          AS trading_days
FROM historical_prices
WHERE date >= date('now', '-30 days')
  AND volatility_7d IS NOT NULL
GROUP BY symbol
ORDER BY avg_volatility_7d DESC;

-- View 6: Average daily volume per symbol
CREATE VIEW IF NOT EXISTS vw_avg_volume AS
SELECT
    symbol,
    ROUND(AVG(volume), 0)  AS avg_volume_30d,
    ROUND(MAX(volume), 0)  AS max_volume_30d,
    ROUND(MIN(volume), 0)  AS min_volume_30d,
    COUNT(*)                AS trading_days
FROM historical_prices
WHERE date >= date('now', '-30 days')
  AND volume > 0
GROUP BY symbol
ORDER BY avg_volume_30d DESC;

-- View 7: Pipeline run summary
CREATE VIEW IF NOT EXISTS vw_pipeline_health AS
SELECT
    run_id,
    status,
    started_at,
    finished_at,
    total_records,
    ROUND(
        (JULIANDAY(finished_at) - JULIANDAY(started_at)) * 86400,
        1
    ) AS duration_seconds,
    errors
FROM pipeline_runs
ORDER BY started_at DESC;

-- View 8: Ingestion success rate by source
CREATE VIEW IF NOT EXISTS vw_ingestion_summary AS
SELECT
    source,
    COUNT(*)                                                AS total_calls,
    SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END)   AS successful,
    SUM(CASE WHEN status = 'failed'  THEN 1 ELSE 0 END)   AS failed,
    ROUND(AVG(latency_ms), 1)                              AS avg_latency_ms,
    SUM(records_fetched)                                   AS total_records_fetched
FROM ingestion_logs
WHERE fetched_at >= datetime('now', '-7 days')
GROUP BY source;
