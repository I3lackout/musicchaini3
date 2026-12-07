from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Type

from blockchain_models import (
    MusicChainLog,
    Track,
    TradeHistory,
    TradeOffer,
    User,
)
from extensions import db


def _serialize_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, bytes):
        return value.decode("utf-8", "ignore")
    return value


def _model_to_dict(obj) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for column in obj.__table__.columns:
        result[column.name] = _serialize_value(getattr(obj, column.name))
    return result


def _collect_rows(model_cls: Type) -> List[Dict[str, Any]]:
    query = db.session.query(model_cls)
    return [_model_to_dict(row) for row in query.all()]


def backup_state(label: Optional[str] = None, *, outdir: Optional[str] = "BackUp") -> Path:
    ts = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    label = (label or "migration").replace(" ", "_")
    path = Path(outdir)
    path.mkdir(parents=True, exist_ok=True)
    filename = path / f"backup_{label}_{ts}.json"

    payload = {
        "label": label,
        "timestamp": ts,
        "users": _collect_rows(User),
        "tracks": _collect_rows(Track),
        "musicchain_logs": _collect_rows(MusicChainLog),
        "trade_history": _collect_rows(TradeHistory),
        "trade_offers": _collect_rows(TradeOffer),
    }

    with filename.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)

    return filename
