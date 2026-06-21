"""Cloud LLM layer — API-key providers with rotation, exhaustion handling, and a
local fallback.

`prorun.sh` / `proshare.sh` flip ``LLM_PROVIDER=cloud`` and hand this module a set
of API keys instead of a local model. It then behaves exactly like
``OllamaProvider`` (same role methods, same schemas, same R2 guarantee that the
LLM only ever returns text/labels) — it just answers from a hosted model.

Robustness is the whole point:

* **Multiple providers.** Groq, Gemini, Cerebras, OpenRouter, Mistral, Together
  (free tiers) plus OpenAI (paid) — anything with an OpenAI-compatible
  ``/chat/completions`` endpoint.
  Each is enabled simply by setting its API key (see ``.env.cloud.example``). You
  can even give several keys to ONE provider (comma-separated) to multiply a free
  tier across accounts.
* **Exhaustion-aware rotation.** A 429 / quota error puts that backend on a
  cooldown (honouring ``Retry-After``) and the next live backend takes over. A
  bad/expired key (401/403) is cooled down for a long time so we stop hammering
  it. Transient 5xx / network errors get a short cooldown.
* **Local fallback.** When every cloud backend is exhausted, we fall back to the
  local Ollama model (if it's reachable), and finally to the deterministic
  ``MockProvider`` — so a session never hard-stops, online or off.

Chain:  cloud backends (rotated)  →  local Ollama  →  Mock.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import AsyncIterator

import httpx

from . import prompts
from .llm import (
    LLM_MODEL,
    TONE_MODEL,
    MockProvider,
    OllamaProvider,
    _is_flagship,
    _ollama_ready,
    extract_json,
)
from .schemas import HeroResult

CLOUD_TIMEOUT = float(os.environ.get("CLOUD_TIMEOUT", "60"))
# Default order to try backends in. Override with CLOUD_PROVIDER_ORDER.
# OpenAI is paid, so it sits last by default — the free tiers are tried first and
# OpenAI is the reliable fallback when they're exhausted.
DEFAULT_ORDER = ["groq", "cerebras", "gemini", "openrouter", "mistral", "together", "openai"]

# Cooldown durations (seconds).
COOLDOWN_RATE_LIMIT = float(os.environ.get("CLOUD_COOLDOWN_RATELIMIT", "45"))
COOLDOWN_ERROR = float(os.environ.get("CLOUD_COOLDOWN_ERROR", "15"))
COOLDOWN_AUTH = float(os.environ.get("CLOUD_COOLDOWN_AUTH", "1800"))  # bad key: back off 30m
# Re-probe a downed local Ollama at most this often (seconds).
OLLAMA_RECHECK = 60.0


# --------------------------------------------------------------------------- #
# .env.cloud loader (no extra dependency)
# --------------------------------------------------------------------------- #
def load_env_files() -> None:
    """Populate missing env vars from backend/.env.cloud (and .env) if present.

    Lets ``uvicorn app.main:app`` pick up cloud keys even without the wrapper
    scripts. Never overrides a var already set in the real environment.
    """
    here = Path(__file__).resolve().parents[1]  # backend/
    for fname in (".env.cloud", ".env"):
        path = here / fname
        if not path.exists():
            continue
        for raw in path.read_text().splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            if line.startswith("export "):
                line = line[len("export ") :]
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val


# --------------------------------------------------------------------------- #
# Provider registry — known OpenAI-compatible, free-tier-friendly endpoints
# --------------------------------------------------------------------------- #
# heavy = reasoning/structuring model; light = cheap classification model
# (router / tone / compression). All overridable via <NAME>_HEAVY_MODEL etc.
REGISTRY = {
    "groq": {
        "base": "https://api.groq.com/openai/v1",
        "heavy": "llama-3.3-70b-versatile",
        "light": "llama-3.1-8b-instant",
        "keys": ["GROQ_API_KEY", "GROQ_API_KEYS"],
    },
    "gemini": {
        "base": "https://generativelanguage.googleapis.com/v1beta/openai",
        "heavy": "gemini-2.0-flash",
        "light": "gemini-2.0-flash-lite",
        "keys": ["GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEYS"],
    },
    "cerebras": {
        "base": "https://api.cerebras.ai/v1",
        "heavy": "llama-3.3-70b",
        "light": "llama3.1-8b",
        "keys": ["CEREBRAS_API_KEY", "CEREBRAS_API_KEYS"],
    },
    "openrouter": {
        "base": "https://openrouter.ai/api/v1",
        "heavy": "meta-llama/llama-3.3-70b-instruct:free",
        "light": "meta-llama/llama-3.1-8b-instruct:free",
        "keys": ["OPENROUTER_API_KEY", "OPENROUTER_API_KEYS"],
    },
    "mistral": {
        "base": "https://api.mistral.ai/v1",
        "heavy": "mistral-large-latest",
        "light": "mistral-small-latest",
        "keys": ["MISTRAL_API_KEY", "MISTRAL_API_KEYS"],
    },
    "together": {
        "base": "https://api.together.xyz/v1",
        "heavy": "meta-llama/Llama-3.3-70B-Instruct-Turbo-Free",
        "light": "meta-llama/Llama-3.3-70B-Instruct-Turbo-Free",
        "keys": ["TOGETHER_API_KEY", "TOGETHER_API_KEYS"],
    },
    # OpenAI — PAID (not a free tier). Native json_object + streaming support.
    "openai": {
        "base": "https://api.openai.com/v1",
        "heavy": "gpt-4o",
        "light": "gpt-4o-mini",
        "keys": ["OPENAI_API_KEY", "OPENAI_API_KEYS"],
    },
}


# --------------------------------------------------------------------------- #
# Errors used to drive cooldown policy
# --------------------------------------------------------------------------- #
class RateLimited(Exception):
    def __init__(self, retry_after: float | None = None):
        super().__init__("rate limited")
        self.retry_after = retry_after


class AuthFailed(Exception):
    pass


# --------------------------------------------------------------------------- #
# A single backend = one (provider, key) pair
# --------------------------------------------------------------------------- #
@dataclass
class CloudBackend:
    name: str          # display name, e.g. "groq#1"
    base_url: str      # ends without trailing slash, e.g. .../openai/v1
    api_key: str
    heavy_model: str
    light_model: str
    # Some Gemini-style endpoints reject `response_format`; we learn that once.
    _no_response_format: bool = field(default=False, repr=False)

    def model_for(self, tier: str) -> str:
        return self.light_model if tier == "light" else self.heavy_model

    def _headers(self) -> dict:
        h = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        if self.base_url.startswith("https://openrouter.ai"):
            # OpenRouter likes attribution headers; harmless elsewhere but scoped.
            h["HTTP-Referer"] = "https://localhost"
            h["X-Title"] = "Live the Path"
        return h

    def _raise_for_policy(self, resp: httpx.Response) -> None:
        if resp.status_code == 429:
            ra = resp.headers.get("retry-after")
            try:
                retry_after = float(ra) if ra is not None else None
            except ValueError:
                retry_after = None
            raise RateLimited(retry_after)
        if resp.status_code in (401, 403):
            raise AuthFailed(f"{self.name}: auth failed ({resp.status_code})")

    async def chat_json(
        self, system: str, user: str, schema: dict, temperature: float, tier: str
    ) -> dict:
        """One structured-output call. Returns a parsed JSON dict (or raises)."""
        guided = (
            f"{user}\n\nRespond with ONLY a single JSON object that matches this "
            f"JSON schema (no prose, no markdown fences):\n{json.dumps(schema)}"
        )
        body = {
            "model": self.model_for(tier),
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": guided},
            ],
            "temperature": temperature,
            "stream": False,
        }
        if not self._no_response_format:
            body["response_format"] = {"type": "json_object"}

        async with httpx.AsyncClient(timeout=CLOUD_TIMEOUT) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions", json=body, headers=self._headers()
            )
            self._raise_for_policy(resp)
            # A 400 specifically about response_format → learn and retry without it.
            if resp.status_code == 400 and "response_format" in resp.text and not self._no_response_format:
                self._no_response_format = True
                body.pop("response_format", None)
                resp = await client.post(
                    f"{self.base_url}/chat/completions", json=body, headers=self._headers()
                )
                self._raise_for_policy(resp)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
        return extract_json(content)

    async def stream_text(
        self, system: str, user: str, temperature: float, tier: str
    ) -> AsyncIterator[str]:
        """Stream plain-text tokens (used for the hero hop's live reasoning)."""
        body = {
            "model": self.model_for(tier),
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": temperature,
            "stream": True,
        }
        async with httpx.AsyncClient(timeout=CLOUD_TIMEOUT) as client:
            async with client.stream(
                "POST", f"{self.base_url}/chat/completions", json=body, headers=self._headers()
            ) as resp:
                self._raise_for_policy(resp)
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    line = line.strip()
                    if not line or not line.startswith("data:"):
                        continue
                    data = line[len("data:") :].strip()
                    if data == "[DONE]":
                        break
                    try:
                        obj = json.loads(data)
                        delta = obj["choices"][0].get("delta", {})
                        chunk = delta.get("content")
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
                    if chunk:
                        yield chunk


def build_backends() -> list[CloudBackend]:
    """Read env keys and materialise the ordered backend list."""
    order = [
        p.strip()
        for p in os.environ.get("CLOUD_PROVIDER_ORDER", ",".join(DEFAULT_ORDER)).split(",")
        if p.strip()
    ]
    backends: list[CloudBackend] = []
    for name in order:
        spec = REGISTRY.get(name)
        if not spec:
            continue
        # Gather all keys for this provider (single var or comma-separated lists).
        raw_keys: list[str] = []
        for env_name in spec["keys"]:
            val = os.environ.get(env_name, "")
            raw_keys += [k.strip() for k in val.split(",") if k.strip()]
        # de-dupe, preserve order
        seen: set[str] = set()
        keys = [k for k in raw_keys if not (k in seen or seen.add(k))]
        if not keys:
            continue
        base = os.environ.get(f"{name.upper()}_BASE_URL", spec["base"]).rstrip("/")
        heavy = os.environ.get(f"{name.upper()}_HEAVY_MODEL", spec["heavy"])
        light = os.environ.get(f"{name.upper()}_LIGHT_MODEL", spec["light"])
        for i, key in enumerate(keys):
            label = name if len(keys) == 1 else f"{name}#{i + 1}"
            backends.append(
                CloudBackend(name=label, base_url=base, api_key=key, heavy_model=heavy, light_model=light)
            )
    return backends


# --------------------------------------------------------------------------- #
# Reasoning prompt for the streamed hero hop (cloud models don't emit Ollama-style
# <think> blocks, so we stream a genuine prose reasoning pass, then structure it).
# --------------------------------------------------------------------------- #
THINK_SYSTEM = """You are reasoning out loud, in the first person, about someone's \
messy high-stakes personal decision. Think through it the way a sharp, warm \
advisor would BEFORE giving any answer: separate the logistics from the real \
question, notice the charged words, name the routes they mentioned and one or two \
they didn't see, and surface the deeper thing underneath. 4-7 sentences of plain \
prose. Do NOT give a recommendation, a ranking, numbers, or JSON — just the \
thinking."""


# --------------------------------------------------------------------------- #
# The provider
# --------------------------------------------------------------------------- #
class CloudProvider(OllamaProvider):
    """API-key provider. Inherits every role method from OllamaProvider; those all
    funnel through ``_chat_json`` / ``stream_hero``, which we override to rotate
    across cloud backends and fall back to local Ollama, then Mock."""

    # sentinels so inherited role methods can signal which model tier they want
    _LIGHT = "__light__"

    def __init__(self, backends: list[CloudBackend]):
        # Give the base class sentinel "models"; our _chat_json maps them to a tier.
        super().__init__(model="__heavy__", tone_model=self._LIGHT)
        self.backends = backends
        self._cooldowns: dict[str, float] = {}
        self._ollama = OllamaProvider()  # real local instance, for fallback only
        self._ollama_ok = False
        self._ollama_checked = 0.0
        self.name = self._summary()

    def _summary(self) -> str:
        names = ",".join(b.name for b in self.backends) or "none"
        return f"cloud[{names}]→ollama→mock"

    # --- cooldown bookkeeping ------------------------------------------------ #
    def _live_backends(self) -> list[CloudBackend]:
        now = time.time()
        return [b for b in self.backends if self._cooldowns.get(b.name, 0.0) <= now]

    def _cooldown(self, backend: CloudBackend, seconds: float, why: str) -> None:
        self._cooldowns[backend.name] = time.time() + seconds
        print(f"[cloud] {backend.name} cooling down {seconds:.0f}s ({why})")

    async def _ollama_available(self) -> bool:
        now = time.time()
        if now - self._ollama_checked > OLLAMA_RECHECK:
            self._ollama_ok = await _ollama_ready(LLM_MODEL)
            self._ollama_checked = now
        return self._ollama_ok

    # --- the seam every role method goes through ----------------------------- #
    async def _chat_json(
        self,
        system: str,
        user: str,
        schema: dict,
        temperature: float = 0.3,
        repair: bool = True,
        model: str | None = None,
    ) -> dict:
        tier = "light" if model == self._LIGHT else "heavy"
        last_exc: Exception | None = None
        for backend in self._live_backends():
            try:
                return await backend.chat_json(system, user, schema, temperature, tier)
            except AuthFailed as exc:
                self._cooldown(backend, COOLDOWN_AUTH, "bad/expired key")
                last_exc = exc
            except RateLimited as exc:
                self._cooldown(backend, exc.retry_after or COOLDOWN_RATE_LIMIT, "rate limit")
                last_exc = exc
            except Exception as exc:  # network, 5xx, malformed JSON
                self._cooldown(backend, COOLDOWN_ERROR, f"{type(exc).__name__}")
                last_exc = exc
        # All cloud backends exhausted → local Ollama, if reachable.
        if await self._ollama_available():
            print("[cloud] all backends exhausted → falling back to local Ollama")
            return await self._ollama._chat_json(
                system, user, schema, temperature, repair,
                model=self._ollama.tone_model if tier == "light" else None,
            )
        # Let the caller's `except` drop to MockProvider (deterministic, offline).
        raise last_exc or RuntimeError("no cloud backend available")

    # --- hero hop: stream real reasoning, then structure it ------------------ #
    async def stream_hero(self, user_text: str) -> AsyncIterator[dict]:
        yield {"type": "stage", "name": "reading"}
        live = self._live_backends()
        if not live:
            async for ev in self._hero_fallback(user_text, reason="no live cloud backend"):
                yield ev
            return

        backend = live[0]
        think_buf: list[str] = []
        emitted_extracting = False
        try:
            async for tok in backend.stream_text(THINK_SYSTEM, user_text, 0.5, "heavy"):
                if not emitted_extracting:
                    yield {"type": "stage", "name": "extracting decision"}
                    emitted_extracting = True
                think_buf.append(tok)
                yield {"type": "think", "text": tok}
            yield {"type": "stage", "name": "mapping routes"}
            think = "".join(think_buf).strip()
            user = f"{user_text}\n\nMy reasoning so far:\n{think}" if think else user_text
            data = await self._chat_json(
                prompts.HOP_A_SYSTEM, user, prompts.HOP_A_SCHEMA, 0.4
            )
            result = HeroResult.model_validate(data)
            yield {"type": "result", "data": result.model_dump()}
        except AuthFailed:
            self._cooldown(backend, COOLDOWN_AUTH, "bad/expired key")
            async for ev in self._hero_fallback(user_text, reason="auth failed"):
                yield ev
        except RateLimited as exc:
            self._cooldown(backend, exc.retry_after or COOLDOWN_RATE_LIMIT, "rate limit")
            async for ev in self._hero_fallback(user_text, reason="rate limited"):
                yield ev
        except Exception as exc:
            self._cooldown(backend, COOLDOWN_ERROR, f"{type(exc).__name__}")
            async for ev in self._hero_fallback(user_text, reason=str(exc)):
                yield ev

    async def _hero_fallback(self, user_text: str, reason: str) -> AsyncIterator[dict]:
        """Local Ollama hero if reachable, else the Mock hero — never hard-stop."""
        yield {"type": "stage", "name": "recovering"}
        if await self._ollama_available():
            print(f"[cloud] hero fallback → local Ollama ({reason})")
            async for ev in self._ollama.stream_hero(user_text):
                yield ev
            return
        print(f"[cloud] hero fallback → mock ({reason})")
        result = (
            self._fallback._flagship_hero()
            if _is_flagship(user_text)
            else self._fallback._generic_hero(user_text)
        )
        yield {"type": "result", "data": result.model_dump(), "fallback": reason}


def build_cloud_provider() -> CloudProvider | None:
    """Return a CloudProvider if at least one API key is configured, else None."""
    load_env_files()
    backends = build_backends()
    if not backends:
        return None
    print(f"[cloud] active backends: {', '.join(b.name for b in backends)}")
    return CloudProvider(backends)
