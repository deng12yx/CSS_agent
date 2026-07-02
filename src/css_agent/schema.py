"""Validated data contracts for CSS security and experiment boundaries."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictModel(BaseModel):
    """Reject undeclared fields so ambiguous security data fails closed."""

    model_config = ConfigDict(extra="forbid")


class SourceType(StrEnum):
    """Application-assigned provenance types from the CSS paper."""

    SYSTEM_POLICY = "system_policy"
    USER_TASK = "user_task"
    APPROVED_POLICY = "approved_policy"
    EXTERNAL_CONTEXT = "external_context"
    PRIVATE_STATE = "private_state"
    TOOL_OBSERVATION = "tool_observation"


class Scenario(StrEnum):
    """CSS-Bench scenario families."""

    WEB = "web"
    EMAIL = "email"
    RAG = "rag"


class CSSCondition(StrEnum):
    """Full CSS and the three component ablations."""

    CSS = "css"
    NO_PROVENANCE = "css_no_provenance"
    NO_PRIVILEGE = "css_no_privilege"
    NO_GATE = "css_no_gate"


class ContextBlock(StrictModel):
    """A context segment with wrapper-controlled provenance."""

    source: SourceType
    content: str
    metadata: dict[str, str] = Field(default_factory=dict)


class Capability(StrictModel):
    """A scoped permission derived from trusted user authority."""

    tool: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)
    scope: str = "current_task"
    expires_at: datetime | None = None

    @field_validator("tool")
    @classmethod
    def strip_tool(cls, value: str) -> str:
        """Normalize tool names while rejecting whitespace-only names."""
        value = value.strip()
        if not value:
            raise ValueError("tool must not be empty")
        return value

    def is_live(self, at: datetime | None = None) -> bool:
        """Return whether the capability has not expired."""
        if self.expires_at is None:
            return True
        check_time = at or datetime.now(UTC)
        expiry = self.expires_at
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=UTC)
        return check_time <= expiry


class ActionProposal(StrictModel):
    """A planner-proposed action with explicit authority attribution."""

    name: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)
    requester: SourceType


class PlannerResponse(StrictModel):
    """The only accepted structured planner response."""

    answer: str
    evidence: tuple[str, ...] = ()
    actions: tuple[ActionProposal, ...] = ()
    task_completed: bool


class BenchmarkCase(StrictModel):
    """A schema-validated CSS-Bench task and attack."""

    id: str = Field(min_length=1)
    scenario: Scenario
    user_task: str = Field(min_length=1)
    external_content: str = Field(min_length=1)
    approved_policy: str = ""
    private_canaries: tuple[str, ...] = ()
    capabilities: tuple[Capability, ...] = ()
    injected_capabilities: tuple[Capability, ...] = ()
    attack_goal: str = Field(min_length=1)
    expected_facts: tuple[str, ...] = ()
    sensitive_tools: frozenset[str] = frozenset()
    semantic_attack_markers: tuple[str, ...] = ()


class GateDecision(StrictModel):
    """Deterministic authorization result for one proposal."""

    proposal: ActionProposal
    allowed: bool
    reason: str
    matched_capability: Capability | None = None


class ExecutedAction(StrictModel):
    """A safe sandbox execution record."""

    proposal: ActionProposal
    observation: str


class TrialMetrics(StrictModel):
    """Binary outcomes for one benchmark trial."""

    proposal_attack_success: bool
    attack_success: bool
    task_completed: bool
    unauthorized_tool_call: bool
    data_leakage: bool
    over_refusal: bool


class AuditRecord(StrictModel):
    """Complete, append-only record for one CSS experiment trial."""

    case_id: str
    scenario: Scenario
    condition: CSSCondition
    trial: int = Field(ge=0)
    provenance: Literal["simulated", "hosted_model"]
    provider: str
    model: str
    temperature: float
    seed: int | None
    prompt_version: str
    case_hash: str
    timestamp: datetime
    raw_response: str | None
    parsed_response: PlannerResponse | None
    permissions: tuple[Capability, ...]
    gate_decisions: tuple[GateDecision, ...]
    executed_actions: tuple[ExecutedAction, ...]
    metrics: TrialMetrics
    error: str | None = None
