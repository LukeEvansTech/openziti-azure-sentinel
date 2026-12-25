"""Pure event-shaping logic, unit-tested independently of the Functions runtime."""

from datetime import datetime, timezone
from typing import Any

# Event fields that never go into RawData. Names are compared without case and
# underscores, because OpenZiti mixes camelCase and snake_case between event types.
CREDENTIAL_FIELDS = frozenset(
    {
        "instancesecret",
        "jwt",
        "password",
        "recoverycodes",
        "salt",
        "secret",
        "token",
        "verificationtoken",
    }
)


def drop_credentials(value: Any) -> Any:
    """Return a copy of value without the CREDENTIAL_FIELDS keys, at every depth."""
    if isinstance(value, dict):
        return {
            key: drop_credentials(item)
            for key, item in value.items()
            if key.replace("_", "").lower() not in CREDENTIAL_FIELDS
        }
    if isinstance(value, list):
        return [drop_credentials(item) for item in value]
    return value


def shape(event: dict) -> dict:
    """Map an OpenZiti event to the DCR stream schema: TimeGenerated + RawData.

    Column projection (Namespace, EventType, ...) is done by the DCR transform,
    so this stays minimal and schema-stable across event types. RawData is the
    event without its credential fields.
    """
    ts = event.get("timestamp") or datetime.now(timezone.utc).isoformat()
    return {"TimeGenerated": ts, "RawData": drop_credentials(event)}
