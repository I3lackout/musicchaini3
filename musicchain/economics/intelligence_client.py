"""Fetch the synthetic Economics Intelligence fixture over local HTTP."""

import argparse
from http.client import HTTPConnection, HTTPException
import json
import os


_FIXTURE_PATH = "/api/v1/integration/economics/synthetic-preview"
_MAX_RESPONSE_BYTES = 128 * 1024


class EconomicsIntelligenceError(RuntimeError):
    """The synthetic preview could not be fetched or verified."""


def fetch_synthetic_preview(port: int, token: str) -> dict:
    """Read the lab fixture without sending platform data."""
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("The local lab port must be an integer between 1 and 65535.")
    if len(token) < 32 or any(not "!" <= char <= "~" for char in token):
        raise ValueError("A local lab token of at least 32 printable ASCII characters is required.")

    connection = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request(
            "GET",
            _FIXTURE_PATH,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
            },
        )
        response = connection.getresponse()
        if response.status in (401, 403):
            raise EconomicsIntelligenceError("The lab rejected the integration token.")
        if response.status == 503:
            raise EconomicsIntelligenceError("The lab integration is disabled or unavailable.")
        if response.status != 200:
            raise EconomicsIntelligenceError(f"The local lab returned HTTP {response.status}.")
        if response.headers.get_content_type() != "application/json":
            raise EconomicsIntelligenceError("The local lab returned an unexpected content type.")
        body = response.read(_MAX_RESPONSE_BYTES + 1)
    except (OSError, HTTPException):
        raise EconomicsIntelligenceError("Could not read the local lab response.") from None
    finally:
        connection.close()

    if len(body) > _MAX_RESPONSE_BYTES:
        raise EconomicsIntelligenceError("The local lab response exceeds the size limit.")
    try:
        preview = json.loads(body)
    except (ValueError, RecursionError):
        raise EconomicsIntelligenceError("The local lab returned invalid JSON.") from None

    if (
        not isinstance(preview, dict)
        or preview.get("evaluation_type") != "read_only_synthetic_snapshot"
        or preview.get("financial_write_access") is not False
        or preview.get("transaction_executed") is not False
    ):
        raise EconomicsIntelligenceError("The local lab response failed the read-only fixture check.")

    return preview


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, type=int, help="Loopback port of the Economics lab")
    args = parser.parse_args()
    try:
        preview = fetch_synthetic_preview(args.port, os.environ.get("I3_ECONOMICS_LOCAL_TOKEN", ""))
    except (ValueError, EconomicsIntelligenceError) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps(preview, indent=2))


if __name__ == "__main__":
    main()
