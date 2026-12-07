"""
ZSTD compression for large economic VM proof payloads.
"""

from __future__ import annotations

import base64
import json
import logging
from typing import Any, Dict, Optional, Tuple

from musicchain.adapters.tia_rewards import _canonical_json_dumps

logger = logging.getLogger(__name__)

COMPRESSION_ZSTD = "zstd"
COMPRESSION_NONE = "none"

_ZSTD_AVAILABLE = False
try:
    import zstandard as zstd

    _ZSTD_AVAILABLE = True
except ImportError:
    zstd = None  # type: ignore


def zstd_available() -> bool:
    return _ZSTD_AVAILABLE


def compress_json_payload(
    data: Dict[str, Any],
    *,
    level: int = 3,
    min_bytes: int = 256,
) -> Tuple[str, str]:
    """
    Compress proof JSON when ZSTD is available and payload is large enough.

    Returns (storage_json, compression_label).
    """
    raw = _canonical_json_dumps(data).encode("utf-8")
    if not _ZSTD_AVAILABLE or len(raw) < min_bytes:
        return _canonical_json_dumps(data), COMPRESSION_NONE

    compressor = zstd.ZstdCompressor(level=level)
    compressed = compressor.compress(raw)
    wrapper = {
        "_compression": COMPRESSION_ZSTD,
        "payload_b64": base64.b64encode(compressed).decode("ascii"),
        "uncompressed_bytes": len(raw),
    }
    return _canonical_json_dumps(wrapper), COMPRESSION_ZSTD


def decompress_json_payload(stored: Any) -> Dict[str, Any]:
    """Decode proof_data_json whether plain JSON or ZSTD-wrapped."""
    if stored is None or stored == "":
        return {}
    if isinstance(stored, dict):
        payload = stored
    else:
        payload = json.loads(stored)

    if payload.get("_compression") == COMPRESSION_ZSTD:
        if not _ZSTD_AVAILABLE:
            raise RuntimeError("zstandard package required to decompress proof payloads")
        blob = base64.b64decode(payload["payload_b64"])
        decompressor = zstd.ZstdDecompressor()
        raw = decompressor.decompress(blob)
        return json.loads(raw.decode("utf-8"))
    return payload
