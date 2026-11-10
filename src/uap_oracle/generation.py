"""Small non-streaming generation seam; no retrieval or source metadata handling."""

import json
import os
import socket
from dataclasses import dataclass
from http.client import HTTPException as HTTPClientError
from typing import Protocol
from urllib.error import URLError
from urllib.request import Request, urlopen


class GenerationFailure(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


class AnswerProvider(Protocol):
    def generate(self, messages: list[dict[str, str]], schema: dict) -> str: ...


@dataclass(frozen=True)
class OllamaProvider:
    base_url: str = "http://localhost:11434"
    model: str = "qwen3.8-27b-16k:latest"
    timeout: float = 120
    max_output_tokens: int = 1536
    max_response_bytes: int = 65536

    def generate(self, messages: list[dict[str, str]], schema: dict) -> str:
        body = json.dumps({
            "model": self.model, "messages": messages, "stream": False,
            "think": False, "format": schema,
            "options": {"temperature": 0, "num_ctx": 16384, "num_predict": self.max_output_tokens},
        }).encode()
        request = Request(self.base_url.rstrip("/") + "/api/chat", data=body,
                          headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw = response.read(self.max_response_bytes + 1)
        except (TimeoutError, socket.timeout) as exc:
            raise GenerationFailure("provider_timeout") from exc
        except URLError as exc:
            code = "provider_timeout" if isinstance(exc.reason, TimeoutError) else "provider_unavailable"
            raise GenerationFailure(code) from exc
        except (OSError, HTTPClientError) as exc:
            raise GenerationFailure("provider_unavailable") from exc
        try:
            if len(raw) > self.max_response_bytes:
                raise ValueError("response too large")
            payload = json.loads(raw)
            if payload.get("done") is not True or payload.get("done_reason") == "length":
                raise ValueError("incomplete generation")
            content = payload["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("missing content")
            return content
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise GenerationFailure("invalid_model_output") from exc


def get_answer_provider() -> AnswerProvider:
    """FastAPI dependency; hosted providers can implement the same single method."""
    return OllamaProvider(
        base_url=os.getenv("UAP_OLLAMA_BASE_URL", "http://localhost:11434"),
        model=os.getenv("UAP_OLLAMA_MODEL", "qwen3.8-27b-16k:latest"),
        timeout=float(os.getenv("UAP_OLLAMA_TIMEOUT", "120")),
        max_output_tokens=int(os.getenv("UAP_OLLAMA_MAX_OUTPUT_TOKENS", "1536")),
        max_response_bytes=int(os.getenv("UAP_OLLAMA_MAX_RESPONSE_BYTES", "65536")),
    )
