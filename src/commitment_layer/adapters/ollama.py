"""
ollama_adapter.py — Commitment Layer v0.4 live inference adapter.

Wraps a local Ollama instance as a callable inference_fn
compatible with CommitmentLayer.

Usage:
    from ollama_adapter import OllamaAdapter
    adapter = OllamaAdapter(model="llama3.2", base_url="http://localhost:11434")
    layer = CommitmentLayer(inference_fn=adapter)

Environment:
    OLLAMA_URL     base URL (default: http://localhost:11434)
    OLLAMA_MODEL   model name  (default: llama3.2)
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any


def _detect_model() -> str:
    """Probe Ollama for available models, return first or default."""
    url = os.environ.get("OLLAMA_URL", "http://localhost:11434")
    model = os.environ.get("OLLAMA_MODEL", "")
    if model:
        return model
    try:
        req = urllib.request.Request(url + "/api/tags")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read())
            tags = data.get("models", [])
            if tags:
                return tags[0]["name"]
    except Exception:
        pass
    return "llama3.2"  # fallback


class OllamaAdapter:
    """Callable that sends messages to Ollama and returns the response text.

    Structured mode: sets system prompt to request JSON output,
    then passes the raw text back for CommitmentLayer to parse.
    """

    def __init__(
        self,
        model: str | None = None,
        base_url: str | None = None,
        structured: bool = True,
        temperature: float = 0.3,
    ) -> None:
        self.model = model or _detect_model()
        self.base_url = (base_url or
                         os.environ.get("OLLAMA_URL",
                                        "http://localhost:11434")).rstrip("/")
        self.structured = structured
        self.temperature = temperature

    def __call__(self, messages: list[dict], system: str) -> str:
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}] + messages,
            "stream": False,
            "options": {"temperature": self.temperature},
        }
        data = json.dumps(payload).encode()
        req = urllib.request.Request(
            self.base_url + "/api/chat",
            data=data,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                body = json.loads(resp.read().decode())
            return body["message"]["content"]
        except urllib.error.HTTPError as e:
            return json.dumps({
                "verdict": f"Ollama error: {e.code} {e.reason}",
                "assumptions": ["The API call failed."],
                "evidence_hooks": [
                    {"claim": str(e.read().decode())[:200],
                     "is_inference": True}
                ],
                "uncertainty": ["Cannot proceed with live inference."],
                "falsifiers": ["If the Ollama server starts responding."],
                "confidence": None,
                "answer_text": f"Ollama returned HTTP {e.code}",
            })
        except urllib.error.URLError as e:
            return json.dumps({
                "verdict": f"Ollama unreachable: {e.reason}",
                "assumptions": ["The server may not be running."],
                "evidence_hooks": [
                    {"claim": f"URL: {self.base_url}",
                     "is_inference": True}
                ],
                "uncertainty": ["Cannot proceed with live inference."],
                "falsifiers": ["If the Ollama server starts."],
                "confidence": None,
                "answer_text": f"Cannot reach Ollama at {self.base_url}",
            })

    def __repr__(self) -> str:
        return f"OllamaAdapter(model={self.model}, url={self.base_url})"
