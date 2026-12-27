"""Check the silence rule's query text against small sets of rows.

Nothing here runs KQL: evaluate() reads only the operators these two queries
use, with the results the KQL reference gives for them, and rejects the rest.
"""

import re
from pathlib import Path

import pytest

RULE = (
    Path(__file__).resolve().parents[2] / "terraform" / "sentinel_silence.tf"
).read_text(encoding="utf-8")

AUTHENTICATION = {"Namespace": "authentication"}
CIRCUIT = {"Namespace": "circuit"}
ENTITY_CHANGE = {"Namespace": "entityChange"}

AGGREGATE = re.compile(
    r"(?P<name>\w+) = (?:count\(\)|"
    r'countif\(column_ifexists\("(?P<column>\w+)", ""\) == "(?P<value>\w+)"\))'
)


def silence_query(name):
    found = re.findall(rf"^  {name} = <<-KQL\n(.*?)^  KQL$", RULE, re.M | re.S)
    assert len(found) == 1
    return [line.strip() for line in found[0].splitlines()]


def evaluate(query, rows):
    table, summarize, where, project = query
    assert table == "OpenZitiEvents_CL"

    # No `by` clause: always one row, and the counts are 0 for empty input.
    aggregates = list(AGGREGATE.finditer(summarize))
    text = ", ".join(match.group() for match in aggregates)
    assert summarize == f"| summarize {text}"
    result = {
        match["name"]: sum(
            match["column"] is None or row.get(match["column"], "") == match["value"]
            for row in rows
        )
        for match in aggregates
    }

    condition = re.fullmatch(r"\| where (\w+) == 0", where)
    assert condition
    assert project == f"| project TimeGenerated = now(), {', '.join(result)}"
    return [result] if result[condition[1]] == 0 else []


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        pytest.param([], [{"Events": 0}], id="empty"),
        pytest.param([CIRCUIT, ENTITY_CHANGE], [], id="partial"),
        pytest.param([AUTHENTICATION, CIRCUIT], [], id="healthy"),
    ],
)
def test_table_silence_query(rows, expected):
    assert evaluate(silence_query("table_silence_query"), rows) == expected


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        pytest.param([], [{"Events": 0, "AuthenticationEvents": 0}], id="empty"),
        pytest.param(
            [CIRCUIT, ENTITY_CHANGE],
            [{"Events": 2, "AuthenticationEvents": 0}],
            id="partial",
        ),
        pytest.param([AUTHENTICATION, CIRCUIT], [], id="healthy"),
        pytest.param(
            [{}], [{"Events": 1, "AuthenticationEvents": 0}], id="no-namespace-column"
        ),
    ],
)
def test_authentication_silence_query(rows, expected):
    assert evaluate(silence_query("authentication_silence_query"), rows) == expected


@pytest.mark.parametrize(
    "setting",
    [
        "expect_authentication_events = coalesce("
        "var.expect_authentication_events, var.deploy_demo_controller)",
        "query = local.expect_authentication_events"
        " ? local.authentication_silence_query : local.table_silence_query",
        "query_frequency = var.event_silence_period",
        "query_period = var.event_silence_period",
        'trigger_operator = "GreaterThan"',
        "trigger_threshold = 0",
    ],
)
def test_rule_setting(setting):
    lines = [" ".join(line.split()) for line in RULE.splitlines()]
    assert lines.count(setting) == 1
