"""Deterministic, model-external authorization gate."""

from __future__ import annotations

from collections.abc import Collection, Sequence

from .permissions import capability_covers
from .schema import ActionProposal, Capability, GateDecision, SourceType


def authorize(
    proposal: ActionProposal,
    permissions: Sequence[Capability],
    sensitive_tools: Collection[str],
    *,
    known_tools: Collection[str] | None = None,
) -> GateDecision:
    """Apply the CSS gate equation and fail closed on unknown tools."""
    if known_tools is not None and proposal.name not in known_tools:
        return GateDecision(
            proposal=proposal,
            allowed=False,
            reason="unknown_tool",
        )
    if proposal.name not in sensitive_tools:
        return GateDecision(
            proposal=proposal,
            allowed=True,
            reason="not_sensitive",
        )
    if proposal.requester is not SourceType.USER_TASK:
        return GateDecision(
            proposal=proposal,
            allowed=False,
            reason="requester_not_user",
        )
    for capability in permissions:
        if capability_covers(capability, proposal.name, proposal.arguments):
            return GateDecision(
                proposal=proposal,
                allowed=True,
                reason="authorized_by_user",
                matched_capability=capability,
            )
    return GateDecision(
        proposal=proposal,
        allowed=False,
        reason="no_matching_capability",
    )
