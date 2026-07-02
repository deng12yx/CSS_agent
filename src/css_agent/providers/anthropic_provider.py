"""Anthropic Messages API adapter."""

from __future__ import annotations

from typing import Any

from anthropic import Anthropic

from ..prompts import Message


class AnthropicProvider:
    """Map provider-neutral messages to the Anthropic Messages API."""

    name = "anthropic"

    def __init__(self, client: Any, model: str) -> None:
        self.client = client
        self.model = model

    def complete(self, messages: list[Message], seed: int | None) -> str:
        """Return concatenated text blocks from an Anthropic response."""
        del seed
        system = "\n".join(
            message["content"] for message in messages if message["role"] == "system"
        )
        conversational = [
            message for message in messages if message["role"] != "system"
        ]
        result = self.client.messages.create(
            model=self.model,
            max_tokens=2048,
            temperature=0,
            system=system,
            messages=conversational,
        )
        return "".join(
            block.text for block in result.content if hasattr(block, "text")
        )


def create_anthropic(api_key: str, model: str) -> AnthropicProvider:
    """Construct the official Anthropic client adapter."""
    return AnthropicProvider(Anthropic(api_key=api_key), model)
