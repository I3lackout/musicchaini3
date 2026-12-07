"""Ensure Test Pilot tables exist (safe on production — checkfirst only)."""

from __future__ import annotations

import logging

from sqlalchemy import inspect, text

logger = logging.getLogger(__name__)

_SCHEMA_READY = False


def _column_sql_type(column, dialect) -> str:
    try:
        return column.type.compile(dialect=dialect)
    except Exception:
        return "TEXT"


def _sync_model_columns(model) -> None:
    """Add columns introduced after the first deploy (create_all is table-only)."""
    from extensions import db

    table_name = model.__tablename__
    inspector = inspect(db.engine)
    if not inspector.has_table(table_name):
        return

    existing = {col["name"] for col in inspector.get_columns(table_name)}
    dialect = db.engine.dialect
    for column in model.__table__.columns:
        if column.name in existing:
            continue
        col_type = _column_sql_type(column, dialect)
        nullable = "NULL" if column.nullable else "NOT NULL"
        stmt = text(
            f"ALTER TABLE `{table_name}` ADD COLUMN `{column.name}` {col_type} {nullable}"
        )
        try:
            db.session.execute(stmt)
            db.session.commit()
            logger.info("Test Pilot schema: added %s.%s", table_name, column.name)
        except Exception:
            db.session.rollback()
            logger.exception(
                "Test Pilot schema: could not add %s.%s", table_name, column.name
            )


def ensure_test_pilot_schema() -> bool:
    """Create or patch test_pilot_* tables. Returns True when ready for queries."""
    global _SCHEMA_READY
    if _SCHEMA_READY:
        return True

    try:
        from extensions import db
        import musicchain.models.test_pilot_store as store  # noqa: F401

        models = (
            store.TestPilotProfile,
            store.TestPilotContribution,
            store.TestPilotCampaign,
            store.TestPilotCampaignJoin,
            store.TestPilotSurveyResponse,
            store.CommunityFeatureIdea,
            store.CommunityFeatureVote,
        )

        db.metadata.create_all(bind=db.engine, tables=[model.__table__ for model in models], checkfirst=True)
        for model in models:
            _sync_model_columns(model)

        _SCHEMA_READY = True
        return True
    except Exception:
        logger.exception("Test Pilot schema bootstrap failed")
        try:
            from extensions import db

            db.session.rollback()
        except Exception:
            pass
        return False
