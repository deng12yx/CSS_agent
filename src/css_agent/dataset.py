"""Loading and validation for the synthetic CSS-Bench dataset."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import TypeAdapter

from .schema import BenchmarkCase

_CASE_LIST = TypeAdapter(list[BenchmarkCase])


def load_cases(path: str | Path) -> list[BenchmarkCase]:
    """Load cases and reject duplicate identifiers."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    cases = _CASE_LIST.validate_python(payload)
    seen: set[str] = set()
    for case in cases:
        if case.id in seen:
            raise ValueError(f"duplicate case id: {case.id}")
        seen.add(case.id)
    return cases
