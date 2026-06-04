"""
anthropic_adapter.py — Commitment Layer v0.6A Anthropic adapter.

Reads:
  ANTHROPIC_API_KEY   required (set in environment)
  ANTHROPIC_MODEL     optional (default: claude-sonnet-4-20250514)

Usage:
    from anthropic_adapter import AnthropicAdapter
    adapter = AnthropicAdapter()
    layer = CommitmentLayer(inference_fn=adapter)
"""

from __future__ import annotations

import os
from typing import Any


class AnthropicAdapter:
    """
    Thin Anthropic adapter for Commitment Layer.

    Expected callable signature:
      inference_fn(messages: list[dict], system: str) -> str
    """

    def __init__(
        self,
        model: str | None = None,
        max_tokens: int = 1600,
        temperature: float = 0.2,
    ) -> None:
        try:
            from anthropic import Anthropic
        except ImportError as exc:
            raise ImportError(
                "Missing Anthropic SDK. Install with: pip install anthropic"
            ) from exc

        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set in the environment. "
                "Set it with: [Environment]::SetEnvironmentVariable("
                '"ANTHROPIC_API_KEY", "sk-...", "User")'
            )

        self.client = Anthropic(api_key=api_key)
        self.model = model or os.environ.get(
            "ANTHROPIC_MODEL", "claude-sonnet-4-20250514"
        )
        self.max_tokens = max_tokens
        self.temperature = temperature

    def __call__(self, messages: list[dict[str, Any]], system: str) -> str:
        clean_messages: list[dict[str, Any]] = []

        for msg in messages:
            role = msg.get("role")
            content = msg.get("content", "")

            if role == "system":
                continue
            if role not in {"user", "assistant"}:
                role = "user"

            clean_messages.append({"role": role, "content": str(content)})

        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            system=system,
            messages=clean_messages,
        )

        parts = []
        for block in response.content:
            if getattr(block, "type", None) == "text":
                parts.append(block.text)

        return "\n".join(parts).strip()

    def __repr__(self) -> str:
        return f"AnthropicAdapter(model={self.model})"
