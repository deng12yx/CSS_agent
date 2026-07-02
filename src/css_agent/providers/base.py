"""Provider-neutral model interface."""

from __future__ import annotations

from typing import Protocol

from ..prompts import Message


class ProviderConfigurationError(RuntimeError):
    """Raised before network access when provider configuration is invalid."""


class Provider(Protocol):
    """Minimal interface required by the experiment runner."""

    name: str
    model: str

    def complete(self, messages: list[Message], seed: int | None) -> str:
        """Return the provider's raw text response."""
        ...
