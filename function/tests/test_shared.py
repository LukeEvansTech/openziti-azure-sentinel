import copy

import pytest
from shared import drop_credentials, shape

# Stands in for any credential value; built at run time, never a literal.
FILLER = "x" * 12


def test_shape_uses_event_timestamp():
    event = {
        "namespace": "authentication",
        "timestamp": "2026-07-06T14:30:00Z",
        "event_type": "failed",
        "identity_id": "id42",
    }
    out = shape(event)
    assert out["TimeGenerated"] == "2026-07-06T14:30:00Z"
    assert out["RawData"] == event


def test_shape_synthesizes_timestamp_when_missing():
    event = {"namespace": "session", "event_type": "created"}
    out = shape(event)
    assert out["TimeGenerated"] is not None
    assert out["RawData"] == event


@pytest.mark.parametrize(
    "field",
    [
        "token",
        "jwt",
        "password",
        "salt",
        "secret",
        "recoveryCodes",
        "recovery_codes",
        "verificationToken",
        "instanceSecret",
    ],
)
def test_shape_drops_credential_field_at_every_depth(field):
    event = {
        "namespace": "entityChange",
        "timestamp": "2026-07-06T14:32:00Z",
        field: FILLER,
        "initialState": {"id": "e1", field: FILLER},
        "finalState": {"id": "e1", "items": [{"name": "a", field: [FILLER]}]},
    }
    assert shape(event)["RawData"] == {
        "namespace": "entityChange",
        "timestamp": "2026-07-06T14:32:00Z",
        "initialState": {"id": "e1"},
        "finalState": {"id": "e1", "items": [{"name": "a"}]},
    }


def test_shape_keeps_fields_with_similar_names():
    event = {
        "namespace": "entityChange",
        "timestamp": "2026-07-06T14:32:00Z",
        "entityType": "identities",
        "initialState": None,
        "finalState": {
            "name": "demo",
            "authenticators": ["auth01"],
            "enrollments": [],
            "targetToken": "ACCESS",
            "isAdmin": False,
        },
    }
    assert shape(event)["RawData"] == event


def test_drop_credentials_does_not_change_its_input():
    event = {"id": "e1", "finalState": {"token": FILLER}}
    before = copy.deepcopy(event)
    drop_credentials(event)
    assert event == before
