"""Explicit runner for Sprint 07 I3TV+ MariaDB up and rollback SQL migrations.

No application imports, no automatic production runs on import.
"""
from __future__ import annotations

from pathlib import Path
import sqlalchemy as sa

SQL_DIR = Path(__file__).resolve().parent / 'sql'
UP_SQL = SQL_DIR / '20261206_01_tv_device_auth_mariadb_up.sql'
ROLLBACK_SQL = SQL_DIR / '20261206_01_tv_device_auth_mariadb_rollback.sql'

ECON_MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / 'economics' / 'migrations'
SUBSCRIPTION_UP_SQL = ECON_MIGRATIONS_DIR / '20261201_01_subscriptions_mariadb_up.sql'
SUBSCRIPTION_ROLLBACK_SQL = ECON_MIGRATIONS_DIR / '20261201_01_subscriptions_mariadb_down.sql'

TABLES = (
    'tv_playback_leases',
    'tv_remote_commands',
    'tv_remote_sessions',
    'tv_rate',
    'tv_devices',
)

SUBSCRIPTION_TABLES = (
    'economics_subscription_provider_event',
    'economics_subscription_audit',
    'economics_subscription_entitlement',
)


def _split_sql(script: str) -> list[str]:
    statements = []
    for raw in script.split(';'):
        lines = [ln for ln in raw.splitlines() if not ln.strip().startswith('--')]
        stmt = '\n'.join(lines).strip()
        if stmt:
            statements.append(stmt)
    return statements


def _run_sql_migration(
    engine: sa.Engine,
    *,
    up_sql: Path,
    rollback_sql: Path,
    tables: tuple[str, ...],
    rollback: bool = False,
    allow_populated_rollback: bool = False,
) -> list[str]:
    executed: list[str] = []
    sql_path = rollback_sql if rollback else up_sql
    statements = _split_sql(sql_path.read_text(encoding='utf-8'))

    with engine.begin() as conn:
        if rollback and not allow_populated_rollback:
            for table in tables:
                exists = conn.execute(
                    sa.text(
                        "SELECT 1 FROM information_schema.tables "
                        "WHERE table_schema = DATABASE() AND table_name = :t LIMIT 1"
                    ),
                    {'t': table},
                ).fetchone()
                if exists:
                    count = conn.execute(sa.text(f'SELECT COUNT(*) FROM `{table}`')).scalar() or 0
                    if int(count) > 0:
                        raise ValueError(f'Refusing rollback on populated table: {table} ({count} rows)')
        for stmt in statements:
            conn.execute(sa.text(stmt))
            executed.append(stmt.splitlines()[0][:80])
    return executed


def apply_mariadb(engine: sa.Engine, *, rollback: bool = False, allow_populated_rollback: bool = False) -> list[str]:
    """Apply Sprint 07 I3TV+ MariaDB migration (or safe rollback) on *engine*."""
    return _run_sql_migration(
        engine,
        up_sql=UP_SQL,
        rollback_sql=ROLLBACK_SQL,
        tables=TABLES,
        rollback=rollback,
        allow_populated_rollback=allow_populated_rollback,
    )


def apply_subscriptions_mariadb(
    engine: sa.Engine,
    *,
    rollback: bool = False,
    allow_populated_rollback: bool = False,
) -> list[str]:
    """Apply I3TV+ subscription entitlement MariaDB migration (or safe rollback) on *engine*."""
    return _run_sql_migration(
        engine,
        up_sql=SUBSCRIPTION_UP_SQL,
        rollback_sql=SUBSCRIPTION_ROLLBACK_SQL,
        tables=SUBSCRIPTION_TABLES,
        rollback=rollback,
        allow_populated_rollback=allow_populated_rollback,
    )
