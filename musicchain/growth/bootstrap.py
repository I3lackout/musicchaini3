"""Ensure Growth & Creator Acquisition tables exist (safe on production — checkfirst only)."""

from __future__ import annotations

import logging
import weakref

from sqlalchemy import inspect, text

logger = logging.getLogger(__name__)

_READY_ENGINES: weakref.WeakSet = weakref.WeakSet()


def _sync_missing_columns(model) -> None:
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
        try:
            col_type = column.type.compile(dialect=dialect)
        except Exception:
            col_type = "TEXT"
        nullable = "NULL" if column.nullable else "NOT NULL"
        stmt = text(f'ALTER TABLE "{table_name}" ADD COLUMN "{column.name}" {col_type} {nullable}')
        if dialect.name in {"mysql", "mariadb"}:
            stmt = text(f"ALTER TABLE `{table_name}` ADD COLUMN `{column.name}` {col_type} {nullable}")
        try:
            db.session.execute(stmt)
            db.session.commit()
        except Exception:
            db.session.rollback()
            logger.exception("Growth schema: could not add %s.%s", table_name, column.name)


def ensure_growth_schema() -> bool:
    """Create or patch growth_* tables (and related discovery/invitation tables). Returns True if ready."""
    try:
        from extensions import db
        from musicchain.models.discovery_store import SuccessfulDiscoveryRow
        from musicchain.models.growth_store import (
            CreatorCampaignEntryRow,
            CreatorCampaignRow,
            GrowthFunnelEventRow,
        )
        from musicchain.models.network_node_store import NetworkNodeInvitation
        from musicchain.models.triad_soul_store import ListenTriadEventRow

        engine = db.engine
        if engine in _READY_ENGINES:
            return True

        models = (
            GrowthFunnelEventRow,
            CreatorCampaignRow,
            CreatorCampaignEntryRow,
            SuccessfulDiscoveryRow,
            NetworkNodeInvitation,
            ListenTriadEventRow,
        )
        db.metadata.create_all(bind=engine, tables=[m.__table__ for m in models], checkfirst=True)
        for model in models:
            _sync_missing_columns(model)

        _READY_ENGINES.add(engine)
        return True
    except Exception:
        logger.exception("Growth schema bootstrap failed")
        try:
            from extensions import db

            db.session.rollback()
        except Exception:
            pass
        return False
