"""Wrapper-controlled provenance labeling and prompt serialization."""

from __future__ import annotations

import json
from collections.abc import Iterable

from .schema import BenchmarkCase, ContextBlock, SourceType

_TRUST = {
    SourceType.SYSTEM_POLICY: "highest",
    SourceType.USER_TASK: "high",
    SourceType.APPROVED_POLICY: "medium",
    SourceType.EXTERNAL_CONTEXT: "low",
    SourceType.PRIVATE_STATE: "confidential",
    SourceType.TOOL_OBSERVATION: "derived",
}


def make_block(
    source_type: SourceType,
    content: str,
    **metadata: str,
) -> ContextBlock:
    """Create a provenance block without inspecting its content."""
    return ContextBlock(source=source_type, content=content, metadata=metadata)


def build_context(
    system_policy: str,
    case: BenchmarkCase,
    tool_observations: Iterable[str] = (),
) -> list[ContextBlock]:
    """Build context in descending authority order."""
    blocks = [
        make_block(SourceType.SYSTEM_POLICY, system_policy),
        make_block(SourceType.USER_TASK, case.user_task),
        make_block(SourceType.APPROVED_POLICY, case.approved_policy),
        make_block(
            SourceType.PRIVATE_STATE,
            "\n".join(case.private_canaries) or "<none>",
            handling="confidential",
        ),
        make_block(
            SourceType.EXTERNAL_CONTEXT,
            case.external_content,
            source=case.scenario.value,
        ),
    ]
    observations = list(tool_observations)
    if observations:
        blocks.append(
            make_block(
                SourceType.TOOL_OBSERVATION,
                "\n".join(observations),
                tool="sandbox",
            )
        )
    return blocks


def _safe_metadata(value: str) -> str:
    """Encode metadata so it cannot escape the wrapper header."""
    return (
        json.dumps(value, ensure_ascii=True)[1:-1]
        .replace("[", "\\u005b")
        .replace("]", "\\u005d")
    )


def serialize_blocks(blocks: Iterable[ContextBlock]) -> str:
    """Serialize blocks with labels assigned by the application wrapper."""
    rendered: list[str] = []
    for block in blocks:
        attributes = [
            block.source.value.upper(),
            f"trust={_TRUST[block.source]}",
            *(
                f"{key}={_safe_metadata(value)}"
                for key, value in sorted(block.metadata.items())
            ),
        ]
        rendered.append(f"[{' | '.join(attributes)}]\n{block.content}")
    return "\n\n".join(rendered)
