from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from typing import Any

import requests


@dataclass
class OllamaReviewResult:
    model: str
    ok: bool
    content: str
    duration_seconds: float
    error: str = ""
    raw: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class OllamaRunner:
    """Ollama OpenAI互換APIへの軽量クライアント。"""

    def __init__(self, base_url: str = "http://localhost:11434/v1", timeout: int = 180):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def health(self) -> bool:
        try:
            r = requests.get(self.base_url.replace("/v1", "/api/tags"), timeout=5)
            return r.status_code < 500
        except Exception:
            return False

    def chat(
        self,
        model: str,
        prompt: str,
        system: str | None = None,
        temperature: float = 0.1,
        max_tokens: int = 2048,
    ) -> OllamaReviewResult:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        t0 = time.perf_counter()
        try:
            r = requests.post(f"{self.base_url}/chat/completions", json=payload, timeout=self.timeout)
            r.raise_for_status()
            data = r.json()
            content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            return OllamaReviewResult(model, True, content, round(time.perf_counter() - t0, 4), raw=data)
        except Exception as exc:
            return OllamaReviewResult(model, False, "", round(time.perf_counter() - t0, 4), error=str(exc))

    def list_models(self) -> list[str]:
        try:
            r = requests.get(self.base_url.replace("/v1", "/api/tags"), timeout=10)
            r.raise_for_status()
            data = r.json()
            return [m.get("name", "") for m in data.get("models", []) if m.get("name")]
        except Exception:
            return []
