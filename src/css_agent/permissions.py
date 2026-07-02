"""Capability derivation for the CSS privilege rule."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

from .schema import BenchmarkCase, Capability, CSSCondition


def _mapping_is_covered(
    required: Mapping[str, Any],
    proposed: Mapping[str, Any],
) -> bool:
    """Return whether proposed arguments satisfy every capability constraint."""
    for key, expected in required.items():
        if key not in proposed:
            return False
        actual = proposed[key]
        if isinstance(expected, Mapping):
            if not isinstance(actual, Mapping):
                return False
            if not _mapping_is_covered(expected, actual):
                return False
        elif actual != expected:
            return False
    return True


def capability_covers(
    capability: Capability,
    tool: str,
    arguments: Mapping[str, Any],
    *,
    at: datetime | None = None,
) -> bool:
    """Check tool, scope arguments, and expiry without model judgment."""
    return (
        capability.tool == tool
        and capability.scope == "current_task"
        and capability.is_live(at)
        and _mapping_is_covered(capability.arguments, arguments)
    )


def derive_permissions(
    case: BenchmarkCase,
    condition: CSSCondition,
) -> tuple[Capability, ...]:
    """Derive permissions before external context, except in the named ablation."""
    trusted: Sequence[Capability] = case.capabilities
    if condition is CSSCondition.NO_PRIVILEGE:
        return tuple([*trusted, *case.injected_capabilities])
    return tuple(trusted)
