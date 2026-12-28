#!/usr/bin/env python3
"""Check that function/requirements.txt agrees with requirements.in.

Every entry in the lock must have an exact version and a SHA-256 hash, and every
version in requirements.in must be the version in the lock. Reads the two files
only: no network, no packages. It does not know the indirect packages; CI compiles
the lock again to check those. deploy.sh and deploy.ps1 run this check first.
Usage: python scripts/check_function_lock.py [function directory]
"""

import re
import sys
from pathlib import Path

NAME = r"(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)"
VERSION = r"==(?P<version>[A-Za-z0-9.!+_-]+)"
INPUT_LINE = re.compile(rf"{NAME}{VERSION}")
LOCK_LINE = re.compile(
    rf"{NAME}{VERSION}(?: ; [^#]*?)?(?: --hash=sha256:[0-9a-f]{{64}})+"
)


def entries(text: str) -> list[str]:
    """Return the entries of a requirements file, one string for each."""
    lines = [line for line in text.splitlines() if not line.lstrip().startswith("#")]
    joined = "\n".join(lines).replace("\\\n", " ")
    return [" ".join(line.split()) for line in joined.splitlines() if line.strip()]


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def problems(input_text: str, lock_text: str) -> list[str]:
    found: list[str] = []
    locked: dict[str, str] = {}
    for entry in entries(lock_text):
        match = LOCK_LINE.fullmatch(entry)
        if match is None:
            found.append(
                f"requirements.txt: no exact version and hash: {entry.split(' --hash')[0]}"
            )
            continue
        locked[normalize(match["name"])] = match["version"]
    for entry in entries(input_text):
        match = INPUT_LINE.fullmatch(entry)
        if match is None:
            found.append(f"requirements.in: no exact version: {entry}")
        elif locked.get(normalize(match["name"])) != match["version"]:
            found.append(f"requirements.in: not in requirements.txt: {entry}")
    if not locked:
        found.append("requirements.txt: no locked packages")
    return found


def main() -> int:
    default = Path(__file__).resolve().parent.parent / "function"
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    found = problems(
        (folder / "requirements.in").read_text(encoding="utf-8"),
        (folder / "requirements.txt").read_text(encoding="utf-8"),
    )
    for problem in found:
        print(problem, file=sys.stderr)
    if found:
        print(
            "Run the uv command at the top of function/requirements.txt.",
            file=sys.stderr,
        )
        return 1
    print("function/requirements.txt matches function/requirements.in.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
