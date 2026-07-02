"""Hosted model provider factory."""

from __future__ import annotations

import os

from .anthropic_provider import create_anthropic
from .base import Provider, ProviderConfigurationError
from .openai_provider import create_openai
from .qwen_provider import create_qwen

_DEFAULT_MODELS = {
    "openai": "gpt-4.1-mini",
    "anthropic": "claude-sonnet-4-20250514",
    "qwen": "qwen-plus",
}
_KEY_VARIABLES = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "qwen": "DASHSCOPE_API_KEY",
}


def create_provider(name: str, model: str | None = None) -> Provider:
    """Create a hosted provider after validating environment credentials."""
    normalized = name.casefold()
    if normalized not in _DEFAULT_MODELS:
        raise ProviderConfigurationError(
            "provider must be one of: openai, anthropic, qwen"
        )
    variable = _KEY_VARIABLES[normalized]
    key = os.getenv(variable)
    if not key:
        raise ProviderConfigurationError(f"missing required environment: {variable}")
    selected_model = model or _DEFAULT_MODELS[normalized]
    if normalized == "openai":
        return create_openai(key, selected_model)
    if normalized == "anthropic":
        return create_anthropic(key, selected_model)
    return create_qwen(key, selected_model)


__all__ = [
    "Provider",
    "ProviderConfigurationError",
    "create_provider",
]
