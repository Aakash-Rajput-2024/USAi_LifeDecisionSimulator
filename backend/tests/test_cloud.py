"""Cloud provider — backend construction, tier→model mapping, and the
exhaustion → rotation → fallback chain. Network-free: backends are stubbed."""

from __future__ import annotations

import asyncio
import time

import pytest

from app import cloud
from app.cloud import (
    AuthFailed,
    CloudBackend,
    CloudProvider,
    RateLimited,
    build_backends,
    build_cloud_provider,
)


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    # Wipe every provider key so tests start from a known-empty environment.
    for spec in cloud.REGISTRY.values():
        for env_name in spec["keys"]:
            monkeypatch.delenv(env_name, raising=False)
    monkeypatch.delenv("CLOUD_PROVIDER_ORDER", raising=False)
    # Don't let a real backend/.env.cloud leak in during build_cloud_provider().
    monkeypatch.setattr(cloud, "load_env_files", lambda: None)


def test_no_keys_means_no_provider():
    assert build_backends() == []
    assert build_cloud_provider() is None


def test_one_key_builds_one_backend(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    backends = build_backends()
    assert [b.name for b in backends] == ["groq"]
    assert backends[0].base_url.startswith("https://api.groq.com")


def test_comma_keys_multiply_a_provider(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "k1, k2 ,k1")  # dupes + spaces collapse
    names = [b.name for b in build_backends()]
    assert names == ["groq#1", "groq#2"]


def test_order_and_multi_provider(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setenv("GROQ_API_KEY", "q")
    monkeypatch.setenv("CLOUD_PROVIDER_ORDER", "gemini,groq")
    assert [b.name for b in build_backends()] == ["gemini", "groq"]


def test_tier_maps_to_model():
    b = CloudBackend("x", "http://x/v1", "k", heavy_model="H", light_model="L")
    assert b.model_for("heavy") == "H"
    assert b.model_for("light") == "L"


def _provider(*backends: CloudBackend) -> CloudProvider:
    p = CloudProvider(list(backends))
    # Pretend local Ollama is unreachable so we exercise the pure-cloud path.
    p._ollama_ok = False
    p._ollama_checked = time.time()
    return p


def test_rotates_past_rate_limited_backend(monkeypatch):
    a = CloudBackend("a", "u", "k", "H", "L")
    b = CloudBackend("b", "u", "k", "H", "L")
    calls: list[str] = []

    async def a_chat(*args, **kw):
        calls.append("a")
        raise RateLimited(retry_after=30)

    async def b_chat(*args, **kw):
        calls.append("b")
        return {"ok": True}

    monkeypatch.setattr(a, "chat_json", a_chat)
    monkeypatch.setattr(b, "chat_json", b_chat)
    p = _provider(a, b)

    out = run(p._chat_json("sys", "user", {"type": "object"}))
    assert out == {"ok": True}
    assert calls == ["a", "b"]
    # a is now on cooldown and skipped entirely on the next call.
    assert [x.name for x in p._live_backends()] == ["b"]


def test_auth_failure_long_cooldown(monkeypatch):
    a = CloudBackend("a", "u", "k", "H", "L")

    async def a_chat(*args, **kw):
        raise AuthFailed("bad key")

    monkeypatch.setattr(a, "chat_json", a_chat)
    p = _provider(a)

    # No other backend and no Ollama → raises, so the role method drops to mock.
    with pytest.raises(Exception):
        run(p._chat_json("sys", "user", {"type": "object"}))
    assert p._cooldowns["a"] - time.time() > cloud.COOLDOWN_AUTH - 5


def test_exhausted_cloud_falls_back_to_mock_role(monkeypatch):
    """When every backend is dead and Ollama is down, the inherited role method
    returns a deterministic Mock result rather than erroring out."""
    a = CloudBackend("a", "u", "k", "H", "L")

    async def boom(*args, **kw):
        raise RuntimeError("down")

    monkeypatch.setattr(a, "chat_json", boom)
    p = _provider(a)

    result = run(p.tone("I feel calm and fine today."))
    assert result.severity in ("calm", "tense", "distress")
