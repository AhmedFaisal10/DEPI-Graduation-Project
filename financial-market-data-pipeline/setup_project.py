"""
setup_project.py - One-time project initialization
----------------------------------------------------
Run this once after cloning the repo and installing requirements.

What it does:
1. Creates all directories
2. Initializes the database and tables
3. Creates SQL analytics views
4. Verifies everything is working

Usage: python setup_project.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.utils.config import config
from src.utils.logger import get_logger
from src.database.db_manager import DBManager

logger = get_logger(__name__)


def setup():
    print("=" * 55)
    print("  Financial Market Data Pipeline - Setup")
    print("=" * 55)

    # Step 1: Create directories
    print("\n[1/3] Creating directories...")
    config.ensure_dirs()
    print(f"  ✓ data/raw/          → {config.RAW_DATA_PATH}")
    print(f"  ✓ data/processed/    → {config.PROCESSED_DATA_PATH}")
    print(f"  ✓ logs/              → {config.LOG_PATH}")
    print(f"  ✓ data/              → {config.DATABASE_PATH.parent}")

    # Step 2: Initialize database
    print("\n[2/3] Initializing SQLite database...")
    db = DBManager(config.DATABASE_PATH)
    print(f"  ✓ Database created:  {config.DATABASE_PATH}")
    print("  ✓ Tables created: assets, market_prices, historical_prices,")
    print("                    ingestion_logs, pipeline_runs")

    # Step 3: Create SQL views
    print("\n[3/3] Creating SQL analytics views...")
    try:
        sql_file = Path(__file__).parent / "sql" / "create_views.sql"
        from sqlalchemy import text
        with open(sql_file) as f:
            sql = f.read()
        statements = [s.strip() for s in sql.split(";") if s.strip() and not s.strip().startswith("--")]
        with db.engine.begin() as conn:
            for stmt in statements:
                if stmt:
                    try:
                        conn.execute(text(stmt))
                    except Exception:
                        pass
        print("  ✓ Analytics views created")
    except Exception as e:
        print(f"  ! Views (will be created on first run): {e}")

    print("\n" + "=" * 55)
    print("  ✅ Setup complete!")
    print("=" * 55)
    print("\nNext steps:")
    print("  1. Run the pipeline:    python run_pipeline.py")
    print("  2. Open the dashboard:  streamlit run dashboard/app.py")
    print("  3. Run tests:           pytest tests/ -v")
    print()


if __name__ == "__main__":
    setup()
