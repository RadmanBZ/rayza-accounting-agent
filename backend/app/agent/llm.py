"""LLM providers behind one small interface.

- GeminiProvider: Google Gemini REST API with native function calling.
- LocalProvider:  deterministic planner used for tests, CI, evals and keyless demos (see local_planner.py).
"""
import hashlib
import math
import re
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from app.config import get_settings


@dataclass
class ToolCall:
    name: str
    args: dict[str, Any]
    id: str = ""


@dataclass
class LLMResponse:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0
    model: str = ""


@dataclass
class Msg:
    role: str  # user | assistant | tool
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_name: str = ""
    tool_result: dict | None = None


class Provider(Protocol):
    name: str

    def generate(self, system: str, messages: list[Msg], tools: list[dict]) -> LLMResponse: ...

    def embed(self, texts: list[str]) -> list[list[float]]: ...


def approx_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def hash_embed(text: str, dim: int) -> list[float]:
    """Offline embedding: signed feature hashing of unigrams + bigrams, L2-normalised."""
    vec = [0.0] * dim
    words = re.findall(r"[a-z0-9%]+", text.lower())
    feats = words + [f"{a}_{b}" for a, b in zip(words, words[1:], strict=False)]
    for f in feats:
        h = int(hashlib.md5(f.encode()).hexdigest(), 16)
        vec[h % dim] += 1.0 if (h >> 8) & 1 else -1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class GeminiProvider:
    name = "gemini"
    BASE = "https://generativelanguage.googleapis.com/v1beta"

    def __init__(self, api_key: str, model: str, embed_model: str, dim: int):
        self.key, self.model, self.embed_model, self.dim = api_key, model, embed_model, dim
        self.http = httpx.Client(timeout=60)

    def _contents(self, messages: list[Msg]) -> list[dict]:
        out = []
        for m in messages:
            if m.role == "user":
                out.append({"role": "user", "parts": [{"text": m.content}]})
            elif m.role == "assistant":
                parts: list[dict] = [{"text": m.content}] if m.content else []
                parts += [{"functionCall": {"name": c.name, "args": c.args}} for c in m.tool_calls]
                out.append({"role": "model", "parts": parts})
            elif m.role == "tool":
                out.append({"role": "user", "parts": [{"functionResponse": {
                    "name": m.tool_name, "response": {"result": m.tool_result}}}]})
        return out

    def generate(self, system: str, messages: list[Msg], tools: list[dict]) -> LLMResponse:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": self._contents(messages),
            "tools": [{"functionDeclarations": tools}] if tools else [],
            "generationConfig": {"temperature": 0.1},
        }
        for attempt in range(3):
            r = self.http.post(f"{self.BASE}/models/{self.model}:generateContent",
                               params={"key": self.key}, json=body)
            if r.status_code not in (429, 500, 503):
                break
            time.sleep(1.5 * (attempt + 1))
        r.raise_for_status()
        data = r.json()
        parts = data["candidates"][0]["content"].get("parts", [])
        usage = data.get("usageMetadata", {})
        return LLMResponse(
            text="".join(p.get("text", "") for p in parts),
            tool_calls=[ToolCall(p["functionCall"]["name"], p["functionCall"].get("args", {}))
                        for p in parts if "functionCall" in p],
            tokens_in=usage.get("promptTokenCount", 0),
            tokens_out=usage.get("candidatesTokenCount", 0),
            model=self.model,
        )

    def embed(self, texts: list[str]) -> list[list[float]]:
        r = self.http.post(
            f"{self.BASE}/models/{self.embed_model}:batchEmbedContents", params={"key": self.key},
            json={"requests": [{"model": f"models/{self.embed_model}", "content": {"parts": [{"text": t}]},
                                "outputDimensionality": self.dim} for t in texts]},
        )
        r.raise_for_status()
        return [e["values"] for e in r.json()["embeddings"]]


class LocalProvider:
    name = "local"

    def __init__(self, dim: int):
        self.dim = dim

    def generate(self, system: str, messages: list[Msg], tools: list[dict]) -> LLMResponse:
        from app.agent.local_planner import respond

        text, calls = respond(system, messages)
        prompt_len = sum(approx_tokens(m.content or str(m.tool_result or "")) for m in messages) + approx_tokens(system)
        return LLMResponse(text=text, tool_calls=calls, tokens_in=prompt_len, tokens_out=approx_tokens(text) + 20 * len(calls),
                           model="local-planner")

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [hash_embed(t, self.dim) for t in texts]


_provider: Provider | None = None


def get_provider() -> Provider:
    global _provider
    if _provider is None:
        s = get_settings()
        if s.llm_provider == "gemini" and s.gemini_api_key:
            _provider = GeminiProvider(s.gemini_api_key, s.gemini_model, s.gemini_embed_model, s.embed_dim)
        else:
            _provider = LocalProvider(s.embed_dim)
    return _provider


def set_provider(p: Provider | None) -> None:
    global _provider
    _provider = p
