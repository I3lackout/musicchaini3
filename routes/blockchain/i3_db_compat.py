"""Schema-tolerant helpers for I3 blockchain ORM queries."""
import json
import logging

from sqlalchemy.exc import OperationalError, ProgrammingError

logger = logging.getLogger(__name__)

_SCHEMA_ERR_MARKERS = (
    "unknown column",
    "no such column",
    "doesn't exist",
    "does not exist",
)


def is_schema_mismatch_error(exc: BaseException) -> bool:
    msg = str(exc).lower()
    return any(marker in msg for marker in _SCHEMA_ERR_MARKERS)


def safe_query_all(query_fn, label: str, default=None):
    """Run a query; on missing-column errors return default and rollback."""
    from extensions import db

    if default is None:
        default = []
    try:
        return query_fn()
    except (OperationalError, ProgrammingError) as exc:
        if is_schema_mismatch_error(exc):
            db.session.rollback()
            logger.exception(
                "%s query failed (schema mismatch — run add_i3_hash_columns.py): %s",
                label,
                exc,
            )
            return default
        raise


def normalize_json_id_list(raw_ids):
    """Parse subblock_ids / i3_block_ids whether list, JSON string, or CSV."""
    if not raw_ids:
        return []
    if isinstance(raw_ids, list):
        return [int(x) for x in raw_ids if str(x).isdigit()]
    if isinstance(raw_ids, str):
        stripped = raw_ids.strip()
        if stripped.startswith("["):
            try:
                parsed = json.loads(stripped)
                if isinstance(parsed, list):
                    return [int(x) for x in parsed if str(x).isdigit()]
            except Exception:
                pass
        return [int(x.strip()) for x in raw_ids.split(",") if x.strip().isdigit()]
    return []
