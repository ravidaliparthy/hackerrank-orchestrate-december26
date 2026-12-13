"""Unified LLM + VLM client with retry/backoff, on-disk prompt-hash cache, and usage tracking."""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = Path(__file__).resolve().parent / ".cache" / "llm"

# Approximate pricing per 1M tokens (USD) for cost estimation
MODEL_PRICING_PER_1M: Dict[str, Tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1": (2.00, 8.00),
    "gemma-4-26b-a4b-it": (0.05, 0.20),
    "gemini-3.1-flash-lite": (0.10, 0.40),
    "gemini-3.5-flash-lite": (0.10, 0.40),
    "gemini-3.5-flash": (0.15, 0.60),
    "gemini-3.6-flash": (0.15, 0.60),
    "gemini-3.8-flash": (0.15, 0.60),
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.5-pro": (1.25, 10.00),
    "gemini-2.0-flash": (0.10, 0.40),
    "claude-3-5-haiku-latest": (0.80, 4.00),
    "claude-3-5-sonnet-latest": (3.00, 15.00),
}


def load_dotenv_files() -> None:
    """Load key=value pairs from .env at repo root or code/ if not already set."""
    for env_path in (REPO_ROOT / ".env", Path(__file__).resolve().parent / ".env"):
        if not env_path.exists():
            continue
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and v and k not in os.environ:
                os.environ[k] = v


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """Estimate USD cost from token counts."""
    m_low = model.lower()
    if m_low.endswith(":free") or ":" in m_low and os.getenv("LLM_PROVIDER", "").lower() == "ollama":
        return 0.0
    in_p, out_p = (0.50, 1.50)
    for key, prices in MODEL_PRICING_PER_1M.items():
        if key in m_low:
            in_p, out_p = prices
            break
    return round((input_tokens * in_p + output_tokens * out_p) / 1_000_000.0, 6)


class LLMClient:
    """Thread-safe OpenAI-compatible (OpenAI, Gemini, OpenRouter) LLM & VLM client."""

    def __init__(
        self,
        model: Optional[str] = None,
        provider: Optional[str] = None,
        use_cache: bool = True,
        timeout: float = 240.0,
    ) -> None:
        load_dotenv_files()
        self.use_cache = use_cache
        if use_cache:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)

        self.provider, self.api_key, self.base_url, default_model = self._resolve_provider(provider)
        self.model = model or os.getenv("LLM_MODEL") or default_model
        self.client = httpx.Client(timeout=timeout)
        self._lock = threading.Lock()
        self._rate_lock = threading.Lock()
        self._last_req_ts = 0.0
        self._min_interval = float(os.getenv("LLM_MIN_INTERVAL_SEC", "1.0" if self.provider == "gemini" else "0.0"))
        self._fallback_models = [
            "gemini-3.5-flash-lite",
            "gemini-3.1-flash-lite",
            "gemini-3.6-flash",
            "gemini-3.8-flash",
            "gemini-3-flash-preview",
            "gemini-3.5-flash",
        ]
        self._exhausted_models: set = set()
        self.stats = {
            "calls": 0,
            "cache_hits": 0,
            "retries": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "cost_usd": 0.0,
        }

    def _resolve_provider(self, provider: Optional[str]) -> Tuple[str, str, str, str]:
        prov = (provider or os.getenv("LLM_PROVIDER") or "").lower().strip()
        if not prov:
            if os.getenv("OPENAI_API_KEY"):
                prov = "openai"
            elif os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"):
                prov = "gemini"
            elif os.getenv("OPENROUTER_API_KEY"):
                prov = "openrouter"
            elif os.getenv("ANTHROPIC_API_KEY"):
                prov = "anthropic"
            else:
                raise RuntimeError(
                    "No LLM API key found. Set OPENAI_API_KEY, GEMINI_API_KEY, OPENROUTER_API_KEY, or ANTHROPIC_API_KEY in .env."
                )

        if prov == "openai":
            return (
                "openai",
                os.environ["OPENAI_API_KEY"],
                os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
                "gpt-4o-mini",
            )
        if prov == "gemini":
            key = os.getenv("GEMINI_API_KEY") or os.environ["GOOGLE_API_KEY"]
            return (
                "gemini",
                key,
                "https://generativelanguage.googleapis.com/v1beta/openai",
                "gemini-3.5-flash-lite",
            )
        if prov == "openrouter":
            return (
                "openrouter",
                os.environ["OPENROUTER_API_KEY"],
                "https://openrouter.ai/api/v1",
                "openai/gpt-4o-mini",
            )
        if prov == "ollama":
            return (
                "ollama",
                "ollama",
                os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
                "qwen2.5:3b",
            )
        raise ValueError(f"Unsupported provider: {prov}")

    def chat(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.0,
        response_format: Optional[Dict[str, Any]] = None,
        model: Optional[str] = None,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Execute a chat completion call with caching and exponential backoff."""
        use_model = model or self.model
        payload: Dict[str, Any] = {
            "model": use_model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        if response_format:
            payload["response_format"] = response_format

        cache_key = hashlib.sha256(
            json.dumps({"provider": self.provider, "payload": payload}, sort_keys=True).encode("utf-8")
        ).hexdigest()
        cache_path = CACHE_DIR / f"{cache_key}.json"

        if self.use_cache and cache_path.exists():
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            with self._lock:
                self.stats["cache_hits"] += 1
            return cached["message"], {
                "model": use_model,
                "provider": self.provider,
                "cached": True,
                "input_tokens": 0,
                "output_tokens": 0,
                "cost_usd": 0.0,
                "latency_ms": 0,
                "retries": 0,
            }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url.rstrip('/')}/chat/completions"

        retries = 0
        t0 = time.perf_counter()
        last_err: Optional[Exception] = None
        for attempt in range(6):
            with self._rate_lock:
                now = time.perf_counter()
                wait = self._min_interval - (now - self._last_req_ts)
                if wait > 0:
                    time.sleep(wait)
                self._last_req_ts = time.perf_counter()
            try:
                if self.provider == "gemini" and payload["model"] in self._exhausted_models:
                    avail = [m for m in self._fallback_models if m not in self._exhausted_models]
                    if avail:
                        payload["model"] = avail[0]
                resp = self.client.post(url, headers=headers, json=payload)
                if resp.status_code in (429, 500, 502, 503, 504):
                    last_err = RuntimeError(f"HTTP {resp.status_code}: {resp.text[:200]}")
                    retries += 1
                    if resp.status_code == 429 and "PerDay" in resp.text and self.provider == "gemini":
                        with self._rate_lock:
                            self._exhausted_models.add(payload["model"])
                            avail = [m for m in self._fallback_models if m not in self._exhausted_models]
                            if avail:
                                payload["model"] = avail[0]
                                continue
                    retry_after = resp.headers.get("Retry-After")
                    wait_s = float(retry_after) if retry_after and retry_after.isdigit() else min(45.0, 5.0 * (2**attempt))
                    if resp.status_code == 429:
                        with self._rate_lock:
                            self._min_interval = min(3.0, self._min_interval + 0.3)
                    time.sleep(wait_s)
                    continue
                resp.raise_for_status()
                data = resp.json()
                latency_ms = round((time.perf_counter() - t0) * 1000, 1)
                msg = data["choices"][0]["message"]
                if self._min_interval > 0.5:
                    with self._rate_lock:
                        self._min_interval = max(0.5, self._min_interval - 0.1)
                usage = data.get("usage") or {}
                in_tok = int(usage.get("prompt_tokens") or 0)
                out_tok = int(usage.get("completion_tokens") or 0)
                cost = estimate_cost_usd(payload["model"], in_tok, out_tok)

                with self._lock:
                    self.stats["calls"] += 1
                    self.stats["retries"] += retries
                    self.stats["input_tokens"] += in_tok
                    self.stats["output_tokens"] += out_tok
                    self.stats["cost_usd"] = round(self.stats["cost_usd"] + cost, 6)

                if self.use_cache:
                    cache_path.write_text(
                        json.dumps({"message": msg, "usage": usage}, ensure_ascii=False),
                        encoding="utf-8",
                    )

                return msg, {
                    "model": payload["model"],
                    "provider": self.provider,
                    "cached": False,
                    "input_tokens": in_tok,
                    "output_tokens": out_tok,
                    "cost_usd": cost,
                    "latency_ms": latency_ms,
                    "retries": retries,
                }
            except Exception as e:
                last_err = e
                retries += 1
                time.sleep(min(16.0, 1.5 * (2**attempt)))

        raise RuntimeError(f"LLM call failed after retries: {last_err}")

    def describe_media(
        self,
        ad_id: str,
        media_type: str,
        images_b64: List[Dict[str, str]],
        question: str,
        model: Optional[str] = None,
    ) -> Tuple[str, Dict[str, Any]]:
        """Call VLM to describe an ad image or video keyframes."""
        use_model = model or os.getenv("VLM_MODEL") or self.model
        content: List[Dict[str, Any]] = [
            {
                "type": "text",
                "text": (
                    f"Inspecting {media_type} for {ad_id}. Frames provided with timestamps: "
                    f"{[f['timestamp'] for f in images_b64]}. Question: {question}\n"
                    "Be factual and cite exact visual details, on-screen text, and timestamps."
                ),
            }
        ]
        for frame in images_b64:
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{frame['b64']}"},
                }
            )
        msg, usage = self.chat(
            messages=[{"role": "user", "content": content}],
            temperature=0.0,
            model=use_model,
        )
        return (msg.get("content") or "").strip(), usage
