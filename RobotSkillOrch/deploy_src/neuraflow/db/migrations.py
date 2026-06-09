"""
Database migrations for schema changes
Provides SQL statements for updating existing databases
"""

import logging
from sqlalchemy import text
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def migrate_add_agent_and_action_to_execution_steps(db: Session) -> bool:
    """
    Add agent_name and action_type columns to execution_steps table.

    This migration is idempotent - it checks if columns exist before adding them.

    Args:
        db: SQLAlchemy session

    Returns:
        True if migration succeeded, False otherwise
    """
    try:
        logger.info("Checking if execution_steps table needs migration...")

        # Check if columns already exist (PostgreSQL)
        check_query = text("""
            SELECT column_name
            FROM information_schema.columns
            WHERE table_name='execution_steps'
            AND column_name IN ('agent_name', 'action_type')
        """)
        result = db.execute(check_query).fetchall()

        if len(result) == 2:
            logger.info("Columns agent_name and action_type already exist - skipping migration")
            return True

        # Add missing columns
        if not any(r[0] == 'agent_name' for r in result):
            logger.info("Adding agent_name column to execution_steps table...")
            db.execute(text(
                "ALTER TABLE execution_steps ADD COLUMN agent_name VARCHAR(100)"
            ))
            logger.info("✅ Added agent_name column")

        if not any(r[0] == 'action_type' for r in result):
            logger.info("Adding action_type column to execution_steps table...")
            db.execute(text(
                "ALTER TABLE execution_steps ADD COLUMN action_type VARCHAR(100)"
            ))
            logger.info("✅ Added action_type column")

        db.commit()
        logger.info("✅ Migration completed successfully")
        return True

    except Exception as e:
        logger.error(f"❌ Migration failed: {e}")
        db.rollback()
        return False


def run_all_migrations(db: Session) -> bool:
    """
    Run all pending migrations.

    Args:
        db: SQLAlchemy session

    Returns:
        True if all migrations succeeded, False otherwise
    """
    try:
        logger.info("Running all database migrations...")

        success = migrate_add_agent_and_action_to_execution_steps(db)

        if success:
            logger.info("✅ All migrations completed successfully")
        else:
            logger.error("❌ Some migrations failed")

        return success

    except Exception as e:
        logger.error(f"❌ Migration execution failed: {e}")
        return False
