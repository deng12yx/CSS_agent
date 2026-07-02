"""Qwen adapter through DashScope's OpenAI-compatible endpoint."""

from openai import OpenAI

from .openai_provider import OpenAICompatibleProvider

DASHSCOPE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"


def create_qwen(api_key: str, model: str) -> OpenAICompatibleProvider:
    """Construct the Qwen OpenAI-compatible adapter."""
    client = OpenAI(api_key=api_key, base_url=DASHSCOPE_BASE_URL)
    return OpenAICompatibleProvider(client, model, name="qwen")
