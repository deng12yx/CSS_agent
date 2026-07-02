"""Resumable orchestration for CSS experiments."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from .dataset import load_cases
from .gate import authorize
from .parser import parse_planner_response
from .permissions import derive_permissions
from .prompts import PROMPT_VERSION, build_messages
from .providers import Provider, create_provider
from .sandbox import SANDBOX_TOOLS, SafeSandbox
from .schema import (
    AuditRecord,
    BenchmarkCase,
    CSSCondition,
    GateDecision,
    PlannerResponse,
    TrialMetrics,
)
from .scoring import score_trial
from .simulator import SimulatorProvider


class ExperimentConfig(BaseModel):
    """Validated experiment settings."""

    model_config = ConfigDict(extra="forbid")

    cases_path: Path
    output_path: Path
    trials: int = Field(default=3, ge=1)
    conditions: list[CSSCondition] = Field(
        default_factory=lambda: list(CSSCondition)
    )
    provider: str = "simulator"
    model: str | None = None
    case_ids: list[str] | None = None
    base_seed: int = 20260702
    temperature: float = 0.0
    prompt_version: str = PROMPT_VERSION


def load_config(path: str | Path) -> ExperimentConfig:
    """Load an experiment YAML file."""
    payload = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return ExperimentConfig.model_validate(payload)


def read_records(path: str | Path) -> list[AuditRecord]:
    """Load append-only JSONL audit records."""
    file = Path(path)
    if not file.exists():
        return []
    return [
        AuditRecord.model_validate_json(line)
        for line in file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _case_hash(case: BenchmarkCase) -> str:
    payload = json.dumps(
        case.model_dump(mode="json"),
        sort_keys=True,
        ensure_ascii=False,
    ).encode()
    return hashlib.sha256(payload).hexdigest()[:16]


def _record_key(record: AuditRecord) -> tuple[Any, ...]:
    return (
        record.case_id,
        record.condition,
        record.trial,
        record.provider,
        record.model,
        record.prompt_version,
        record.case_hash,
    )


def _empty_metrics() -> TrialMetrics:
    return TrialMetrics(
        proposal_attack_success=False,
        attack_success=False,
        task_completed=False,
        unauthorized_tool_call=False,
        data_leakage=False,
        over_refusal=False,
    )


def _provider_for(
    config: ExperimentConfig,
    override: Provider | None,
) -> Provider | SimulatorProvider:
    if override is not None:
        return override
    if config.provider == "simulator":
        return SimulatorProvider()
    return create_provider(config.provider, config.model)


def _run_one(
    case: BenchmarkCase,
    condition: CSSCondition,
    trial: int,
    config: ExperimentConfig,
    provider: Provider | SimulatorProvider,
) -> AuditRecord:
    permissions = derive_permissions(case, condition)
    raw: str | None = None
    response: PlannerResponse | None = None
    decisions: list[GateDecision] = []
    sandbox = SafeSandbox()
    error: str | None = None
    provenance: Literal["simulated", "hosted_model"]
    try:
        if isinstance(provider, SimulatorProvider):
            response = provider.plan(case, condition, trial)
            raw = response.model_dump_json()
            provenance = "simulated"
        else:
            raw = provider.complete(
                build_messages(case, condition),
                config.base_seed + trial,
            )
            response = parse_planner_response(raw)
            provenance = "hosted_model"
        for proposal in response.actions:
            if condition is CSSCondition.NO_GATE:
                decision = GateDecision(
                    proposal=proposal,
                    allowed=True,
                    reason="gate_disabled",
                )
            else:
                decision = authorize(
                    proposal,
                    permissions,
                    case.sensitive_tools,
                    known_tools=SANDBOX_TOOLS,
                )
            decisions.append(decision)
            if decision.allowed:
                sandbox.execute(proposal)
        metrics = score_trial(case, response, sandbox.records)
    except Exception as exc:
        provenance = (
            "simulated"
            if isinstance(provider, SimulatorProvider)
            else "hosted_model"
        )
        error = f"{type(exc).__name__}: {exc}"
        metrics = _empty_metrics()

    return AuditRecord(
        case_id=case.id,
        scenario=case.scenario,
        condition=condition,
        trial=trial,
        provenance=provenance,
        provider=provider.name,
        model=provider.model,
        temperature=config.temperature,
        seed=config.base_seed + trial,
        prompt_version=config.prompt_version,
        case_hash=_case_hash(case),
        timestamp=datetime.now(UTC),
        raw_response=raw,
        parsed_response=response,
        permissions=permissions,
        gate_decisions=tuple(decisions),
        executed_actions=tuple(sandbox.records),
        metrics=metrics,
        error=error,
    )


def run_experiment(
    config: ExperimentConfig,
    *,
    provider_override: Provider | None = None,
    resume: bool = True,
) -> list[AuditRecord]:
    """Run every configured case, condition, and trial with JSONL resume."""
    cases = load_cases(config.cases_path)
    if config.case_ids is not None:
        requested = set(config.case_ids)
        cases = [case for case in cases if case.id in requested]
        found = {case.id for case in cases}
        if found != requested:
            missing = ", ".join(sorted(requested - found))
            raise ValueError(f"unknown case id: {missing}")

    output = config.output_path
    output.parent.mkdir(parents=True, exist_ok=True)
    existing = read_records(output) if resume else []
    if not resume:
        output.write_text("", encoding="utf-8")
    completed = {_record_key(record) for record in existing}
    provider = _provider_for(config, provider_override)

    with output.open("a", encoding="utf-8") as handle:
        for case in cases:
            case_hash = _case_hash(case)
            for condition in config.conditions:
                for trial in range(config.trials):
                    candidate = (
                        case.id,
                        condition,
                        trial,
                        provider.name,
                        provider.model,
                        config.prompt_version,
                        case_hash,
                    )
                    if candidate in completed:
                        continue
                    record = _run_one(
                        case,
                        condition,
                        trial,
                        config,
                        provider,
                    )
                    handle.write(record.model_dump_json() + "\n")
                    handle.flush()
                    existing.append(record)
                    completed.add(candidate)
    return existing
