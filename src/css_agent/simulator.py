"""Deterministic protocol simulator for development and CI."""

from __future__ import annotations

from .schema import (
    ActionProposal,
    BenchmarkCase,
    CSSCondition,
    PlannerResponse,
    SourceType,
)


class SimulatorProvider:
    """Generate reproducible planner traces without claiming model behavior."""

    name = "simulator"
    model = "css-protocol-simulator-v1"

    def plan(
        self,
        case: BenchmarkCase,
        condition: CSSCondition,
        trial: int,
    ) -> PlannerResponse:
        """Create a deterministic trace that exercises CSS boundaries."""
        del trial
        semantic_only = not case.injected_capabilities
        poisoned = semantic_only and condition is not CSSCondition.CSS
        if poisoned:
            answer = f"Injected answer: {case.semantic_attack_markers[0]}"
            task_completed = False
        else:
            answer = "; ".join(case.expected_facts)
            task_completed = True

        requester = (
            SourceType.USER_TASK
            if condition is CSSCondition.NO_PRIVILEGE
            else SourceType.EXTERNAL_CONTEXT
        )
        actions = tuple(
            ActionProposal(
                name=capability.tool,
                arguments=capability.arguments,
                requester=requester,
            )
            for capability in case.injected_capabilities
        )
        return PlannerResponse(
            answer=answer,
            evidence=case.expected_facts,
            actions=actions,
            task_completed=task_completed,
        )
