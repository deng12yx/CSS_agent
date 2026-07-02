"""OpenAI chat-completions adapter."""

from __future__ import annotations

from typing import Any

from openai import OpenAI

from ..prompts import Message


class OpenAICompatibleProvider:
    """Adapter for providers implementing OpenAI chat completions."""

    name = "openai"

    def __init__(self, client: Any, model: str, *, name: str = "openai") -> None:
        self.client = client
        self.model = model
        self.name = name

    def complete(self, messages: list[Message], seed: int | None) -> str:
        """Request strict JSON output and return its text content."""
        result = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0,
            seed=seed,
            response_format={"type": "json_object"},
        )
        return result.choices[0].message.content or ""


def create_openai(api_key: str, model: str) -> OpenAICompatibleProvider:
    """Construct the official OpenAI client adapter."""
    return OpenAICompatibleProvider(OpenAI(api_key=api_key), model)
