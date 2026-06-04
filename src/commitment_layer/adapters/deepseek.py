"""
deepseek_adapter.py — Commitment Layer v0.6B DeepSeek adapter.

Reads:
  DEEPSEEK_API_KEY  required
  DEEPSEEK_MODEL    required (no default — fail closed)

Usage:
    from deepseek_adapter import DeepSeekAdapter
    adapter = DeepSeekAdapter()
    layer = CommitmentLayer(inference_fn=adapter)
"""

from __future__ import annotations

import os
from typing import Any


class DeepSeekAdapter:
    """
    DeepSeek adapter for Commitment Layer.
    Uses OpenAI-compatible API. Fails closed unless keys are set.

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
            from openai import OpenAI
        except ImportError as exc:
            raise ImportError(
                "Missing OpenAI SDK (required for DeepSeek API). "
                "Install with: pip install openai"
            ) from exc

        api_key = os.environ.get("DEEPSEEK_API_KEY")
        if not api_key:
            raise RuntimeError(
                "DEEPSEEK_API_KEY is not set. "
                "Set it with: [Environment]::SetEnvironmentVariable("
                '"DEEPSEEK_API_KEY", "...", "User")'
            )

        model_name = model or os.environ.get("DEEPSEEK_MODEL")
        if not model_name:
            raise RuntimeError(
                "DEEPSEEK_MODEL is not set. "
                "This adapter fails closed without an explicit model."
            )

        self.client = OpenAI(
            api_key=api_key,
            base_url="https://api.deepseek.com",
        )
        self.model = model_name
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

        response = self.client.chat.completions.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            messages=[{"role": "system", "content": system}] + clean_messages,
        )

        return response.choices[0].message.content.strip()

    def __repr__(self) -> str:
        return f"DeepSeekAdapter(model={self.model})"
