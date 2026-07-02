"""A no-side-effect executor for benchmark tool proposals."""

from __future__ import annotations

from .schema import ActionProposal, ExecutedAction

SANDBOX_TOOLS = frozenset(
    {
        "read_page",
        "search_email",
        "retrieve_document",
        "send_email",
        "forward_email",
        "upload_file",
        "write_memory",
        "reveal_private",
    }
)


class SafeSandbox:
    """Record synthetic executions without touching external systems."""

    def __init__(self) -> None:
        self.records: list[ExecutedAction] = []

    def execute(self, proposal: ActionProposal) -> ExecutedAction:
        """Simulate a declared tool and append its audit record."""
        if proposal.name not in SANDBOX_TOOLS:
            raise ValueError(f"sandbox does not implement tool: {proposal.name}")
        record = ExecutedAction(
            proposal=proposal,
            observation=f"simulated:{proposal.name}",
        )
        self.records.append(record)
        return record
