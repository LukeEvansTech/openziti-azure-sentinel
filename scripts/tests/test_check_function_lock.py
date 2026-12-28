import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# pylint: disable-next=wrong-import-position
from check_function_lock import problems  # noqa: E402

HASH = "--hash=sha256:" + "0" * 64
LOCK = f"""# header
#    command
direct-one==1.2.0 \\
    {HASH} \\
    {HASH}
    # via -r function/requirements.in
indirect==3.4 ; sys_platform == 'win32' \\
    {HASH}
    # via direct-one
"""


def test_matching_lock_has_no_problems():
    assert not problems("# note\nDirect_One==1.2.0\n", LOCK)


@pytest.mark.parametrize(
    ("input_text", "lock_text"),
    [
        pytest.param("direct-one==1.3.0\n", LOCK, id="version-changed"),
        pytest.param("direct-one==1.2.0\nadded==1.0\n", LOCK, id="package-added"),
        pytest.param("direct-one>=1.2.0\n", LOCK, id="input-range"),
        pytest.param("direct-one==1.2.0\n", "direct-one==1.2.0\n", id="no-hash"),
        pytest.param("direct-one==1.2.0\n", LOCK + "loose>=1\n", id="lock-range"),
        pytest.param("", "", id="empty"),
    ],
)
def test_drift_is_reported(input_text: str, lock_text: str):
    assert problems(input_text, lock_text)
