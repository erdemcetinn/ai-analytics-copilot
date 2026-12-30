"""Claude client. Tests swap in a fake LLM instead of the real model."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from src.copilot import config


@dataclass(frozen=True)
class LLMReply:
    text: str
    input_tokens: int
    output_tokens: int


class LLM(Protocol):
    def complete(self, system: str, messages: list[dict]) -> LLMReply: ...


class BedrockClaude:
    """Claude on Amazon Bedrock. AWS credentials come from the local AWS configuration."""

    def __init__(self, model_id: str = config.MODEL_ID, region: str = config.AWS_REGION) -> None:
        from anthropic import AnthropicBedrock

        self._client = AnthropicBedrock(aws_region=region)
        self._model_id = model_id

    def complete(self, system: str, messages: list[dict]) -> LLMReply:
        response = self._client.messages.create(
            model=self._model_id,
            max_tokens=config.MAX_TOKENS,
            thinking={"type": "adaptive"},
            # The system text (table cards) is identical for every question, so it is cached.
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=messages,
        )
        if response.stop_reason == "refusal":
            raise RuntimeError("The model declined to answer this request.")
        if response.stop_reason == "max_tokens":
            raise RuntimeError("The model response was cut off (max_tokens).")
        text = "".join(block.text for block in response.content if block.type == "text")
        usage = response.usage
        input_tokens = (
            usage.input_tokens
            + (usage.cache_read_input_tokens or 0)
            + (usage.cache_creation_input_tokens or 0)
        )
        return LLMReply(text=text, input_tokens=input_tokens, output_tokens=usage.output_tokens)
