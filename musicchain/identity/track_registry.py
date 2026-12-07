"""TrackRegistry — Flask singleton for identity lookup by track_id."""

from __future__ import annotations

from typing import Dict, Iterable, Optional

from musicchain.identity.track_identity import TrackIdentity


class TrackRegistry:
    """Process-local cache; identity resolved from DB on miss."""

    def __init__(self) -> None:
        self._cache: Dict[int, TrackIdentity] = {}

    def clear(self) -> None:
        self._cache.clear()

    def get(self, session, track_id: int) -> Optional[TrackIdentity]:
        tid = int(track_id)
        if tid in self._cache:
            return self._cache[tid]

        from blockchain_models import Track

        row = session.get(Track, tid)
        if not row:
            return None
        identity = TrackIdentity.from_track_row(row)
        self._cache[tid] = identity
        return identity

    def get_required(self, session, track_id: int) -> TrackIdentity:
        identity = self.get(session, track_id)
        if identity is None:
            tid = int(track_id)
            from musicchain.identity.track_identity import resolve_track_code

            return TrackIdentity(
                track_id=tid,
                code=resolve_track_code(track_id=tid),
                title=f"Track {tid}",
                creator="Unknown",
                aliases=[],
            )
        return identity

    def get_many(self, session, track_ids: Iterable[int]) -> Dict[int, TrackIdentity]:
        out: Dict[int, TrackIdentity] = {}
        missing: list[int] = []
        for raw_id in track_ids:
            if not raw_id:
                continue
            tid = int(raw_id)
            if tid in self._cache:
                out[tid] = self._cache[tid]
            else:
                missing.append(tid)

        if missing:
            from blockchain_models import Track

            rows = (
                session.query(Track)
                .filter(Track.id.in_(missing))
                .all()
            )
            found = {int(r.id): r for r in rows}
            for tid in missing:
                row = found.get(tid)
                if row:
                    identity = TrackIdentity.from_track_row(row)
                else:
                    identity = self.get_required(session, tid)
                self._cache[tid] = identity
                out[tid] = identity
        return out


_registry = TrackRegistry()


def get_track_registry() -> TrackRegistry:
    return _registry


def get_track_identity(session, track_id: int) -> TrackIdentity:
    return _registry.get_required(session, int(track_id))
