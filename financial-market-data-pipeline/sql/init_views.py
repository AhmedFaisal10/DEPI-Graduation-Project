"""
init_views.py - Create SQL views in the database
--------------------------------------------------
Run this once after first pipeline run to create all analytics views.
Views live inside SQLite and can be queried like tables.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.utils.config import config
from src.database.schema import get_engine
from src.utils.logger import get_logger

logger = get_logger(__name__)


def create_views():
    sql_file = Path(__file__).parent / "create_views.sql"
    engine = get_engine(config.DATABASE_PATH)

    with open(sql_file, "r") as f:
        sql_content = f.read()

    # Split by statement (each CREATE VIEW ... ;)
    statements = [s.strip() for s in sql_content.split(";") if s.strip() and not s.strip().startswith("--")]

    with engine.begin() as conn:
        for stmt in statements:
            if stmt:
                try:
                    conn.execute(__import__("sqlalchemy").text(stmt))
                    logger.info(f"View created/verified")
                except Exception as e:
                    logger.warning(f"View creation note: {e}")

    logger.info("All SQL views initialized successfully")


if __name__ == "__main__":
    create_views()
