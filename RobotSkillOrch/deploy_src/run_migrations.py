#!/usr/bin/env python3
"""
Database migration runner
Run this script after deploying code changes to apply database schema changes

Usage:
    python run_migrations.py
"""

import sys
import logging
from neuraflow.db.base import SessionLocal, init_db
from neuraflow.db.migrations import run_all_migrations

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """Run all database migrations."""
    try:
        logger.info("Initializing database connection...")
        db = SessionLocal()

        logger.info("Running migrations...")
        success = run_all_migrations(db)

        db.close()

        if success:
            logger.info("✅ All migrations completed successfully")
            return 0
        else:
            logger.error("❌ Migrations completed with errors")
            return 1

    except Exception as e:
        logger.error(f"❌ Failed to run migrations: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
