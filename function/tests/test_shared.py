import copy
import json
import runpy
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
from shared import drop_credentials, shape

# Stands in for any credential value; built at run time, never a literal.
FILLER = "x" * 12


def test_policy_sample_has_send_time():
    script = Path(__file__).resolve().parents[2] / "scripts" / "inject_sample_events.py"
    samples = runpy.run_path(str(script))
    policy = next(
        e for e in samples["SAMPLES"] if e.get("entityType") == "servicePolicies"
    )
    before = policy.copy()
    now = datetime(2030, 1, 1, tzinfo=timezone.utc)
    event = json.loads(samples["sample_message"](policy, now))
    assert shape(event)["RawData"]["timestamp"] == now.isoformat()
    assert policy == before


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


@pytest.mark.parametrize("fields", [{}, {"timestamp": ""}, {"timestamp": None}])
def test_shape_synthesizes_timestamp_when_missing_or_empty(fields):
    event = {"namespace": "session", "event_type": "created", **fields}
    original = event.copy()
    now = datetime(2030, 1, 1, tzinfo=timezone.utc)
    with patch("shared.datetime") as clock:
        clock.now.return_value = now
        out = shape(event)
        clock.now.assert_called_once_with(timezone.utc)
    assert out == {"TimeGenerated": now.isoformat(), "RawData": original}
    assert event == original


def test_dcr_projects_the_shaped_time_unchanged():
    # Check the configured transform without running KQL in Azure.
    monitor = Path(__file__).resolve().parents[2] / "terraform" / "monitor.tf"
    text = monitor.read_text(encoding="utf-8")
    query = text.split("transform_kql = <<-KQL", 1)[1].split("KQL", 1)[0]
    before, projection = query.rsplit("| project ", 1)
    assert "TimeGenerated" not in before
    assert "TimeGenerated" in [column.strip() for column in projection.split(",")]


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
