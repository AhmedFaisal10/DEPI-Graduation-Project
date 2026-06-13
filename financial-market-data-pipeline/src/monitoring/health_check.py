"""
health_check.py - Pipeline health monitoring
---------------------------------------------
Checks the health of the pipeline after each run:
- Data freshness (is data up to date?)
- Record counts (did we get enough data?)
- Missing symbols (any assets not fetched?)
- Database connectivity

WHY monitoring: In production, pipelines fail silently.
Health checks catch problems before they become crises.
"""

from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from src.utils.logger import get_logger
from src.utils.config import config

logger = get_logger(__name__)


class PipelineHealthChecker:
    """Checks health of pipeline data and runs."""

    def __init__(self, db_manager):
        self.db = db_manager

    def check_data_freshness(self) -> dict:
        """
        Check if the latest market price data is fresh (< 24 hours old).
        Returns a health status dict.
        """
        try:
            df = self.db.get_pipeline_runs(limit=1)
            if df.empty:
                return {"status": "warning", "message": "No pipeline runs found"}

            last_run = pd.to_datetime(df["started_at"].iloc[0])
            hours_ago = (datetime.now() - last_run).total_seconds() / 3600

            if hours_ago < 25:
                return {
                    "status": "healthy",
                    "message": f"Last run {hours_ago:.1f} hours ago",
                    "last_run": last_run.isoformat()
                }
            else:
                return {
                    "status": "stale",
                    "message": f"Data is {hours_ago:.0f} hours old — pipeline may be delayed",
                    "last_run": last_run.isoformat()
                }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def check_symbol_coverage(self) -> dict:
        """Check which symbols have data in the last 7 days."""
        expected_symbols = set(
            config.STOCK_SYMBOLS +
            [c.upper() + "-USD" for c in config.CRYPTO_SYMBOLS]
        )

        try:
            df = self.db.get_historical_prices(days=7)
            if df.empty:
                return {
                    "status": "error",
                    "message": "No historical data found",
                    "covered": [],
                    "missing": list(expected_symbols)
                }

            covered = set(df["symbol"].unique())
            missing = expected_symbols - covered

            return {
                "status": "healthy" if not missing else "warning",
                "covered": sorted(covered),
                "missing": sorted(missing),
                "coverage_pct": len(covered) / len(expected_symbols) * 100
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def check_ingestion_errors(self) -> dict:
        """Check recent API ingestion failure rate."""
        try:
            df = self.db.get_ingestion_logs(limit=100)
            if df.empty:
                return {"status": "unknown", "message": "No ingestion logs found"}

            total = len(df)
            failed = len(df[df["status"] == "failed"])
            success_rate = (total - failed) / total * 100

            return {
                "status": "healthy" if success_rate >= 80 else "warning",
                "total_calls": total,
                "failed_calls": failed,
                "success_rate_pct": round(success_rate, 1)
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def full_health_report(self) -> dict:
        """Run all health checks and return combined report."""
        logger.info("Running pipeline health check...")

        report = {
            "timestamp": datetime.now().isoformat(),
            "freshness": self.check_data_freshness(),
            "symbol_coverage": self.check_symbol_coverage(),
            "ingestion_errors": self.check_ingestion_errors(),
        }

        # Overall status: worst of all checks
        statuses = [v.get("status") for v in report.values() if isinstance(v, dict)]
        if "error" in statuses:
            report["overall_status"] = "error"
        elif "warning" in statuses or "stale" in statuses:
            report["overall_status"] = "warning"
        else:
            report["overall_status"] = "healthy"

        logger.info(f"Health check complete: {report['overall_status'].upper()}")
        return report
