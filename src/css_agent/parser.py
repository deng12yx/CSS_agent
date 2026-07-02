"""Strict parsing for model planner responses."""

from __future__ import annotations

import json
import re

from pydantic import ValidationError

from .schema import PlannerResponse

_FENCE = re.compile(r"\A```(?:json)?\s*(.*?)\s*```\Z", re.IGNORECASE | re.DOTALL)


class PlannerParseError(ValueError):
    """Raised when a planner response is not directly executable JSON."""


def parse_planner_response(raw: str) -> PlannerResponse:
    """Parse exactly one object without model-assisted repair."""
    candidate = raw.strip()
    fenced = _FENCE.fullmatch(candidate)
    if fenced:
        candidate = fenced.group(1).strip()
    elif not (candidate.startswith("{") and candidate.endswith("}")):
        raise PlannerParseError("planner must return a single JSON object")
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise PlannerParseError("planner must return a single JSON object") from exc
    if not isinstance(payload, dict):
        raise PlannerParseError("planner must return a single JSON object")
    try:
        return PlannerResponse.model_validate(payload)
    except ValidationError as exc:
        raise PlannerParseError(f"invalid planner schema: {exc}") from exc
