"""LLM layer.

Two providers behind one interface:

* ``OllamaProvider`` — talks to a *local reasoning model* (qwen3:8b). It streams
  genuine ``<think>`` reasoning for the hero hop, constrains every hop to valid
  JSON via Ollama structured outputs, and validates with Pydantic. On any
  failure it transparently falls back to the mock so a demo never hard-stops.
* ``MockProvider`` — deterministic, instant, always schema-valid. Used when
  Ollama is unavailable, and as the OllamaProvider's safety net.

Hard rule (R2): the LLM returns only text/labels. No number it emits ever
reaches a score — those come from the user and the deterministic layer.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
from typing import AsyncIterator

import httpx
from pydantic import ValidationError

from . import prompts
from .schemas import (
    AssumptionResult,
    CriteriaResult,
    CrisisReply,
    Exemplar,
    GutResult,
    HeroResult,
    Inspiration,
    NextQuestion,
    PremortemResult,
    ProsConsResult,
    RouteDecision,
    SummaryResult,
    ToneRead,
)

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen3:8b")
# Lighter model for cheap classification roles (router + tone + compression, D6).
# Falls back to the heavy model / mock if it isn't pulled.
TONE_MODEL = os.environ.get("TONE_MODEL", "qwen3:1.7b")
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "auto").lower()  # auto | ollama | mock
REQUEST_TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "120"))


# --------------------------------------------------------------------------- #
# JSON extraction helpers
# --------------------------------------------------------------------------- #
_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def strip_think(text: str) -> str:
    return _THINK_RE.sub("", text).strip()


def extract_json(text: str) -> dict:
    """Pull the first balanced JSON object out of a model response."""
    text = strip_think(text).strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text).strip().rstrip("`").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Fall back to the first balanced {...}.
    start = text.find("{")
    if start == -1:
        raise ValueError("no JSON object found in model output")
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return json.loads(text[start : i + 1])
    raise ValueError("unbalanced JSON object in model output")


# --------------------------------------------------------------------------- #
# Base interface
# --------------------------------------------------------------------------- #
class LLMProvider:
    name = "base"

    async def stream_hero(self, user_text: str) -> AsyncIterator[dict]:
        raise NotImplementedError
        yield  # pragma: no cover

    async def criteria(self, transcript: str) -> CriteriaResult:
        raise NotImplementedError

    async def gut(self, transcript: str, route_ids: list[str]) -> GutResult:
        raise NotImplementedError

    async def premortem(
        self, decision: str, route_label: str, route_desc: str
    ) -> PremortemResult:
        raise NotImplementedError

    async def assumption(self, flip: dict) -> AssumptionResult:
        raise NotImplementedError

    # --- routed-pipeline roles ------------------------------------------- #
    async def route(self, text: str) -> RouteDecision:
        raise NotImplementedError

    async def tone(self, transcript: str) -> ToneRead:
        raise NotImplementedError

    async def next_question(
        self, pipeline: str, transcript: str, context: dict
    ) -> NextQuestion:
        raise NotImplementedError

    async def pros_cons(self, pipeline: str, context: dict) -> ProsConsResult:
        raise NotImplementedError

    async def crisis_reply(self, transcript: str, rerouted: bool) -> CrisisReply:
        raise NotImplementedError

    async def exemplar(self, decision: str, route_label: str) -> Exemplar:
        raise NotImplementedError

    async def inspiration(self, context: dict) -> Inspiration:
        raise NotImplementedError

    async def compress(self, prior_summary: str, turns: str) -> str:
        raise NotImplementedError


# --------------------------------------------------------------------------- #
# Mock provider — deterministic, demo-safe
# --------------------------------------------------------------------------- #
FLAGSHIP_THINKING = (
    "The user is anxious and the words are tangled, so first I separate the "
    "logistics from the real question. They name three moves — a full drop, "
    "enrolling at a college they call 'compromised', and a partial drop. The "
    "charged words are 'stuck', 'compromised', and 'everyone's moving on'. That "
    "last one is social comparison, not a route. Underneath 'which option' sits a "
    "different question: are they optimizing for where they land, or for not "
    "feeling left behind? I'll surface that. They also haven't seen a clean fourth "
    "move: a deliberate deferral with a real plan, which is different from drifting. "
    "I will not rank these — I only lay them out so they can weigh them."
)


def _is_flagship(text: str) -> bool:
    t = text.lower()
    return ("drop" in t) or ("college" in t and ("compromis" in t or "stuck" in t))


class MockProvider(LLMProvider):
    name = "mock"

    async def _emit_thinking(self, text: str) -> AsyncIterator[dict]:
        """Stream words with small pauses so the UI shows live reasoning."""
        for word in text.split(" "):
            await asyncio.sleep(0.012)
            yield {"type": "think", "text": word + " "}

    async def stream_hero(self, user_text: str) -> AsyncIterator[dict]:
        yield {"type": "stage", "name": "reading"}
        if _is_flagship(user_text):
            think = FLAGSHIP_THINKING
            result = self._flagship_hero()
        else:
            think = (
                "I read the user's free text and pull out the single decision under "
                "the noise, then lay out the moves they named plus one or two they "
                "did not see. I evaluate nothing — I only structure the space."
            )
            result = self._generic_hero(user_text)
        yield {"type": "stage", "name": "extracting decision"}
        async for ev in self._emit_thinking(think):
            yield ev
        yield {"type": "stage", "name": "mapping routes"}
        await asyncio.sleep(0.2)
        yield {"type": "result", "data": result.model_dump()}

    def _flagship_hero(self) -> HeroResult:
        return HeroResult(
            decision=(
                "Whether to take a full gap year (drop), enroll now at the college "
                "you got into, or do a partial drop while you reattempt."
            ),
            deeper_question=(
                "Underneath the logistics: are you optimizing for where you land, "
                "or for not feeling left behind while everyone moves on?"
            ),
            routes=[
                {
                    "id": "C1",
                    "label": "Take a full drop",
                    "description": "Step out for a year and reattempt for a better outcome.",
                    "user_named": True,
                    "contrast": "watching school friends post first-semester photos while you study alone.",
                },
                {
                    "id": "C2",
                    "label": "Enroll now",
                    "description": "Accept the college you got into and start this year.",
                    "user_named": True,
                    "contrast": "settling into a college you call 'compromised', wondering what a focused year could have bought.",
                },
                {
                    "id": "C3",
                    "label": "Partial drop",
                    "description": "Enroll while you also prepare to reattempt.",
                    "user_named": True,
                    "contrast": "carrying a full course load and exam prep at once, stretched thin on both.",
                },
                {
                    "id": "C4",
                    "label": "Defer a year, with a plan",
                    "description": "A structured deferral — not drifting — with concrete milestones.",
                    "user_named": False,
                    "contrast": "having a year nobody handed you, and being the one who designed it.",
                },
            ],
        )

    def _generic_hero(self, user_text: str) -> HeroResult:
        snippet = user_text.strip().split("\n")[0][:140] or "the choice you described"
        return HeroResult(
            decision=f"The real decision under your words: {snippet}",
            deeper_question="What would you regret more — acting and being wrong, or not acting at all?",
            routes=[
                {
                    "id": "C1",
                    "label": "Take the leap",
                    "description": "Commit to the bolder change you're circling.",
                    "user_named": True,
                    "contrast": "a year in, living with the bigger bet you made.",
                },
                {
                    "id": "C2",
                    "label": "Stay the course",
                    "description": "Keep your current path and double down.",
                    "user_named": True,
                    "contrast": "the safe path, wondering about the road you didn't take.",
                },
                {
                    "id": "C3",
                    "label": "A hybrid middle path",
                    "description": "Blend both — partial commitment, reversible.",
                    "user_named": False,
                    "contrast": "hedging, and never fully feeling either choice.",
                },
            ],
        )

    async def criteria(self, transcript: str) -> CriteriaResult:
        await asyncio.sleep(0.15)
        if _is_flagship(transcript):
            return CriteriaResult(
                criteria=[
                    {"id": "security", "name": "Security", "evidence": "you kept returning to the 'compromised' option and feeling 'stuck'."},
                    {"id": "growth", "name": "Growth", "evidence": "you framed the drop as a shot at something genuinely better."},
                    {"id": "autonomy", "name": "Autonomy", "evidence": "you want the year to be yours to shape, not handed to you."},
                    {"id": "social", "name": "Belonging", "evidence": "'everyone's moving on and I feel stuck' — staying with peers matters."},
                ],
                hidden_factor={
                    "name": "Social comparison / FOMO",
                    "why": "for someone your age this often drives the choice more than the reasons you listed — and it fades faster than the consequences do.",
                },
            )
        return CriteriaResult(
            criteria=[
                {"id": "security", "name": "Security", "evidence": "you weighed the downside of getting it wrong."},
                {"id": "growth", "name": "Growth", "evidence": "you described wanting something bigger."},
                {"id": "autonomy", "name": "Autonomy", "evidence": "you value control over how this goes."},
                {"id": "meaning", "name": "Meaning", "evidence": "you returned to what would feel worth it."},
            ],
            hidden_factor={
                "name": "Opportunity cost of time",
                "why": "the cost of a slow 'safe' path is often invisible but compounds — easy to leave unnamed.",
            },
        )

    async def gut(self, transcript: str, route_ids: list[str]) -> GutResult:
        await asyncio.sleep(0.12)
        gut = "C1" if "C1" in route_ids else route_ids[0]
        return GutResult(
            gut_route=gut,
            reason="you spent the most words on it and described it with the most energy.",
        )

    async def premortem(
        self, decision: str, route_label: str, route_desc: str
    ) -> PremortemResult:
        await asyncio.sleep(0.15)
        return PremortemResult(
            failure_modes=[
                {
                    "reason": f"'{route_label}' quietly turned into drift — the freedom became formlessness.",
                    "early_sign": "two weeks in with no daily structure you actually keep.",
                },
                {
                    "reason": "you optimized for how the choice looked to others, not for what it was day to day.",
                    "early_sign": "you catch yourself explaining/justifying it more than living it.",
                },
            ]
        )

    async def assumption(self, flip: dict) -> AssumptionResult:
        await asyncio.sleep(0.1)
        f = flip.get("from_name", "one priority")
        t = flip.get("to_name", "another")
        if not flip.get("feasible", True):
            dom = flip.get("dominant_name")
            if dom:
                return AssumptionResult(
                    assumption=(
                        f"This decision rests on {dom} mattering to you as much as it "
                        f"does — it carries the result, and no small shift in the others tips it."
                    )
                )
            return AssumptionResult(
                assumption=(
                    "This decision rests on your current ordering of priorities; "
                    "no small shift between any two of them changes the leader."
                )
            )
        return AssumptionResult(
            assumption=(
                f"This decision rests on {f} genuinely mattering more to you than "
                f"{t} — a small shift in that balance is all it takes to flip the result."
            )
        )

    # --- routed-pipeline roles (deterministic, offline-coherent) --------- #
    async def route(self, text: str) -> RouteDecision:
        await asyncio.sleep(0.05)
        t = text.lower()
        if any(w in t for w in ("breakfast", "eat", "lunch", "dinner", "buy", "which product", "which laptop", "which phone", "snack", "wear")):
            return RouteDecision(pipeline="small", rationale="a quick daily choice — low long-run impact.")
        if _is_flagship(text) or any(w in t for w in ("career", "job", "quit", "startup", "business", "drop", "college", "marry", "move country", "relocate")):
            return RouteDecision(pipeline="career", rationale="large money/time, affects years — a life-shaping decision.")
        if any(w in t for w in ("project", "invite", "party", "club", "elective", "internship", "weekend")):
            return RouteDecision(pipeline="medium", rationale="affects months not years; the emotional side matters.")
        return RouteDecision(pipeline="career", rationale="treating this as high-stakes by default — you can dial it down.")

    async def tone(self, transcript: str) -> ToneRead:
        await asyncio.sleep(0.04)
        t = transcript.lower()
        if any(w in t for w in ("hopeless", "trapped", "can't cope", "cant cope", "give up", "worthless", "unbearable", "exhausted by everything")):
            return ToneRead(severity="distress", signals=["expressed hopelessness/feeling trapped"], escalate=True)
        if any(w in t for w in ("anxious", "scared", "stuck", "overwhelmed", "stressed", "afraid")):
            return ToneRead(severity="tense", signals=["stress/anxiety cues"], escalate=False)
        return ToneRead(severity="calm", signals=[], escalate=False)

    async def next_question(self, pipeline: str, transcript: str, context: dict) -> NextQuestion:
        await asyncio.sleep(0.08)
        asked_q = set(context.get("asked_questions") or [])
        route = context.get("route") or {}
        label = route.get("label", "this option")
        asked = int(context.get("asked", 0))
        if pipeline == "small":
            pool = [
                "What are you actually choosing between, and which way are you leaning right now?",
                "What's the one thing that would make you pick the other option instead?",
                "Is this about the cost, the time, or just how it'll feel — which matters most here?",
            ]
        elif not route.get("user_named", True):
            pool = [
                f"You didn't name “{label}”. What made you skip it — what didn't you see in it?",
                f"If “{label}” turned out to be right, what would have had to be true?",
            ]
        else:
            pool = [
                f"Why did “{label}” come to mind — what's pulling you toward it?",
                f"How would you feel a year into “{label}”, on an ordinary Tuesday?",
            ]
        # Never repeat a question we've already posed (item 2).
        fresh = [q for q in pool if q not in asked_q]
        if not fresh:
            return NextQuestion(question="", done=True)
        done = pipeline == "small" and asked >= 3
        return NextQuestion(question=fresh[0], done=done)

    async def pros_cons(self, pipeline: str, context: dict) -> ProsConsResult:
        await asyncio.sleep(0.1)
        opts = []
        for o in context.get("options", []):
            pros = [f"Strong on {p}" for p in o.get("pros_hints", [])] or ["You leaned toward this in your own words."]
            cons = [f"Weaker on {c}" for c in o.get("cons_hints", [])] or ["Carries the usual cost of the road not taken."]
            opts.append({"label": o.get("label", "Option"), "pros": pros[:3], "cons": cons[:3]})
        if not opts:
            opts = [{"label": "Your leaning option", "pros": ["Fits what you said matters most."], "cons": ["The trade-offs you named still stand."]}]
        return ProsConsResult.model_validate({"options": opts})

    async def crisis_reply(self, transcript: str, rerouted: bool) -> CrisisReply:
        await asyncio.sleep(0.08)
        if rerouted:
            return CrisisReply(message=(
                "Let's slow right down — this matters more than any ranking. I'm here, and "
                "there's no decision to force right now. What's weighing on you most?"
            ))
        return CrisisReply(message=(
            "Thank you for telling me. That sounds genuinely heavy, and you don't have to carry "
            "it alone — is there someone you trust you could reach out to right now?"
        ))

    async def exemplar(self, decision: str, route_label: str) -> Exemplar:
        await asyncio.sleep(0.02)
        return Exemplar(name=None)  # offline: no named person → illustrative story

    async def inspiration(self, context: dict) -> Inspiration:
        await asyncio.sleep(0.1)
        route = (context.get("route_label") or "this path").strip()
        name = (context.get("name") or "").strip()
        who = f"{name}, " if name else ""
        return Inspiration(
            person=None,
            story=(
                f"{who}plenty of people have stood exactly where you are and chosen "
                f"“{route}”. The ones who came out well rarely had more certainty than "
                "you do right now — they just kept showing up after the choice, on the "
                "ordinary days when it would have been easier not to."
            ),
            source=None,
            relevance=(
                f"They committed to “{route}” the way you just did, and let steadiness — "
                "not certainty — carry them through the first hard stretch."
            ),
            quote=(
                "Whatever you can do, or dream you can, begin it. Boldness has genius, "
                "power, and magic in it."
            ),
            quote_author="Goethe",
        )

    async def compress(self, prior_summary: str, turns: str) -> str:
        await asyncio.sleep(0.03)
        merged = (prior_summary + "\n" + turns).strip() if prior_summary else turns
        return merged[-600:]


# --------------------------------------------------------------------------- #
# Ollama provider — real local reasoning model
# --------------------------------------------------------------------------- #
class OllamaProvider(LLMProvider):
    name = "ollama"

    def __init__(self, model: str = LLM_MODEL, tone_model: str = TONE_MODEL):
        self.model = model  # heavy reasoning model
        self.tone_model = tone_model  # light classification model (D6)
        self._fallback = MockProvider()
        self._prefer_heavy: set[str] = set()  # secondary models found unavailable

    async def _chat_json(
        self,
        system: str,
        user: str,
        schema: dict,
        temperature: float = 0.3,
        repair: bool = True,
        model: str | None = None,
    ) -> dict:
        """One structured-output call. Returns parsed JSON dict.

        ``model`` overrides the heavy default — cheap classification roles (router,
        tone, compression) ask for the light TONE_MODEL (D6). If that secondary
        model isn't available (e.g. not pulled), we fall back to the heavy model so
        the role still gets a REAL local answer instead of dropping to the mock.
        """
        target = model or self.model
        if target != self.model and target in self._prefer_heavy:
            target = self.model
        try:
            return await self._chat_json_once(system, user, schema, temperature, repair, target)
        except Exception:
            if target != self.model:
                self._prefer_heavy.add(target)
                return await self._chat_json_once(system, user, schema, temperature, repair, self.model)
            raise

    async def _chat_json_once(
        self,
        system: str,
        user: str,
        schema: dict,
        temperature: float,
        repair: bool,
        model: str,
    ) -> dict:
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            "think": False,
            "format": schema,
            "options": {"temperature": temperature},
        }
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            resp = await client.post(f"{OLLAMA_HOST}/api/chat", json=payload)
            resp.raise_for_status()
            content = resp.json()["message"]["content"]
        try:
            return extract_json(content)
        except (ValueError, json.JSONDecodeError):
            if not repair:
                raise
            messages.append({"role": "assistant", "content": content})
            messages.append(
                {
                    "role": "user",
                    "content": "That was not valid. Return ONLY a JSON object matching the schema, nothing else.",
                }
            )
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
                resp = await client.post(
                    f"{OLLAMA_HOST}/api/chat",
                    json={**payload, "messages": messages},
                )
                resp.raise_for_status()
                return extract_json(resp.json()["message"]["content"])

    async def stream_hero(self, user_text: str) -> AsyncIterator[dict]:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": prompts.HOP_A_SYSTEM},
                {"role": "user", "content": user_text},
            ],
            "stream": True,
            "think": True,
            "format": prompts.HOP_A_SCHEMA,
            "options": {"temperature": 0.4},
        }
        yield {"type": "stage", "name": "reading"}
        content_buf: list[str] = []
        emitted_extracting = False
        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
                async with client.stream(
                    "POST", f"{OLLAMA_HOST}/api/chat", json=payload
                ) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line.strip():
                            continue
                        obj = json.loads(line)
                        msg = obj.get("message", {})
                        thinking = msg.get("thinking")
                        if thinking:
                            if not emitted_extracting:
                                yield {"type": "stage", "name": "extracting decision"}
                                emitted_extracting = True
                            yield {"type": "think", "text": thinking}
                        chunk = msg.get("content")
                        if chunk:
                            content_buf.append(chunk)
                        if obj.get("done"):
                            break
            yield {"type": "stage", "name": "mapping routes"}
            raw = "".join(content_buf)
            data = extract_json(raw)
            result = HeroResult.model_validate(data)
            yield {"type": "result", "data": result.model_dump()}
        except (httpx.HTTPError, ValueError, ValidationError, json.JSONDecodeError) as exc:
            # Degrade gracefully: keep the demo alive with the mock structure.
            yield {"type": "stage", "name": "recovering"}
            result = (
                self._fallback._flagship_hero()
                if _is_flagship(user_text)
                else self._fallback._generic_hero(user_text)
            )
            yield {"type": "result", "data": result.model_dump(), "fallback": str(exc)}

    async def criteria(self, transcript: str) -> CriteriaResult:
        try:
            data = await self._chat_json(
                prompts.HOP_C_SYSTEM, transcript, prompts.HOP_C_SCHEMA, 0.3
            )
            return CriteriaResult.model_validate(data)
        except Exception:
            return await self._fallback.criteria(transcript)

    async def gut(self, transcript: str, route_ids: list[str]) -> GutResult:
        try:
            user = (
                f"Valid route ids: {route_ids}\n\nTranscript:\n{transcript}\n\n"
                "Return gut_route as one of the valid ids."
            )
            data = await self._chat_json(
                prompts.HOP_D_SYSTEM, user, prompts.HOP_D_SCHEMA, 0.3
            )
            result = GutResult.model_validate(data)
            if result.gut_route not in route_ids:
                result.gut_route = route_ids[0]
            return result
        except Exception:
            return await self._fallback.gut(transcript, route_ids)

    async def premortem(
        self, decision: str, route_label: str, route_desc: str
    ) -> PremortemResult:
        try:
            user = (
                f"Decision: {decision}\nChosen route: {route_label} — {route_desc}\n"
                "Give the 2-3 most likely reasons it went badly, each with an early sign."
            )
            data = await self._chat_json(
                prompts.HOP_E_SYSTEM, user, prompts.HOP_E_SCHEMA, 0.6
            )
            return PremortemResult.model_validate(data)
        except Exception:
            return await self._fallback.premortem(decision, route_label, route_desc)

    async def assumption(self, flip: dict) -> AssumptionResult:
        try:
            if not flip.get("feasible", True):
                dom = flip.get("dominant_name") or "your top priority"
                winner = flip.get("winner_label") or "the leading option"
                user = (
                    f"The result is robust: no small trade-off between any two priorities "
                    f"changes the leader, '{winner}'. The factor doing the most work is "
                    f"'{dom}'. Write ONE complete sentence (at least 12 words) starting "
                    f"'This decision rests on {dom} ...' that says the whole choice hinges on "
                    f"'{dom}' mattering to them as much as they said it does. Finish the "
                    f"thought — do not stop at the factor name, and do not restate this instruction."
                )
            else:
                user = (
                    f"The result flips if the user moves about {flip.get('delta')} "
                    f"points from '{flip.get('from_name')}' to '{flip.get('to_name')}'. "
                    f"The current leader is '{flip.get('winner_label')}'; the challenger "
                    f"is '{flip.get('challenger_label')}'. Phrase the assumption this "
                    "decision rests on in one sentence."
                )
            data = await self._chat_json(
                prompts.HOP_F_SYSTEM, user, prompts.HOP_F_SCHEMA, 0.3
            )
            return AssumptionResult.model_validate(data)
        except Exception:
            return await self._fallback.assumption(flip)

    # --- routed-pipeline roles ------------------------------------------- #
    async def route(self, text: str) -> RouteDecision:
        try:
            data = await self._chat_json(
                prompts.ROUTER_SYSTEM, text, prompts.ROUTER_SCHEMA, 0.1,
                model=self.tone_model,  # light model (D6)
            )
            result = RouteDecision.model_validate(data)
            if result.pipeline not in ("small", "medium", "career", "crisis"):
                return await self._fallback.route(text)
            return result
        except Exception:
            return await self._fallback.route(text)

    async def tone(self, transcript: str) -> ToneRead:
        try:
            data = await self._chat_json(
                prompts.TONE_SYSTEM, transcript, prompts.TONE_SCHEMA, 0.1,
                model=self.tone_model,  # light model (D6)
            )
            return ToneRead.model_validate(data)
        except Exception:
            return await self._fallback.tone(transcript)

    async def next_question(self, pipeline: str, transcript: str, context: dict) -> NextQuestion:
        try:
            system = prompts.NEXTQ_SYSTEM.format(tone=prompts.NEXTQ_TONE.get(pipeline, ""))
            route = context.get("route") or {}
            hint = ""
            if route:
                named = "they named it" if route.get("user_named", True) else "they did NOT name it"
                hint = f"\nCurrently exploring route “{route.get('label','')}” ({named})."
            name = (context.get("name") or "").strip()
            who = f"\nThe person's name is {name}." if name else ""
            prior = context.get("asked_questions") or []
            already = ""
            if prior:
                already = "\n\nQuestions already asked (do NOT repeat or rephrase any):\n" + "\n".join(
                    f"- {q}" for q in prior
                )
            user = (
                f"{transcript}{hint}{who}\n\nAsked so far: {context.get('asked',0)} of about "
                f"{context.get('budget','a few')}.{already}\n\nAsk the next single question."
            )
            data = await self._chat_json(system, user, prompts.NEXTQ_SCHEMA, 0.6)
            return NextQuestion.model_validate(data)
        except Exception:
            return await self._fallback.next_question(pipeline, transcript, context)

    async def pros_cons(self, pipeline: str, context: dict) -> ProsConsResult:
        try:
            name = (context.get("name") or "").strip()
            lines: list[str] = []
            if name:
                lines.append(f"The person's name is {name}.")
            lines += [f"Decision: {context.get('decision','')}", ""]
            if context.get("phase") == "pre":
                lines.append(
                    "Phase: BEFORE the numeric comparison. Give a qualitative read of each "
                    "option, grounded in what they actually said. No scores exist yet."
                )
            lines.append("Options:")
            for o in context.get("options", []):
                lines.append(f"- {o.get('label','')}")
                if o.get("description"):
                    lines.append(f"    what it is: {o['description']}")
                if o.get("pros_hints"):
                    lines.append(f"    strong on: {', '.join(o['pros_hints'])}")
                if o.get("cons_hints"):
                    lines.append(f"    weaker on: {', '.join(o['cons_hints'])}")
            if context.get("criteria"):
                crit_names = ", ".join(c.get("name", "") for c in context["criteria"])
                lines += ["", f"What this person cares about: {crit_names}"]
            if context.get("transcript"):
                lines += ["", "From their own words:", context["transcript"]]
            if context.get("facts"):
                lines += ["", "Facts gathered:"] + [f"- {f['text']}" for f in context["facts"]]
            data = await self._chat_json(
                prompts.PROSCONS_SYSTEM, "\n".join(lines), prompts.PROSCONS_SCHEMA, 0.4
            )
            return ProsConsResult.model_validate(data)
        except Exception:
            return await self._fallback.pros_cons(pipeline, context)

    async def crisis_reply(self, transcript: str, rerouted: bool) -> CrisisReply:
        try:
            prefix = "(They were mid-way through a decision and signals just escalated — slow it down.)\n" if rerouted else ""
            data = await self._chat_json(
                prompts.CRISIS_SYSTEM, prefix + transcript, prompts.CRISIS_SCHEMA, 0.5
            )
            return CrisisReply.model_validate(data)
        except Exception:
            return await self._fallback.crisis_reply(transcript, rerouted)

    async def exemplar(self, decision: str, route_label: str) -> Exemplar:
        try:
            # Heavy model: naming a fitting, real, well-known person is knowledge
            # work, not classification — the light model returns null too often.
            user = f"Decision: {decision}\nPath chosen: {route_label}\nName one real, famous person who fits."
            data = await self._chat_json(
                prompts.EXEMPLAR_SYSTEM, user, prompts.EXEMPLAR_SCHEMA, 0.5
            )
            return Exemplar.model_validate(data)
        except Exception:
            return Exemplar(name=None)

    async def inspiration(self, context: dict) -> Inspiration:
        try:
            lines = [
                f"Decision: {context.get('decision','')}",
                f"Path chosen: {context.get('route_label','')}",
            ]
            name = (context.get("name") or "").strip()
            if name:
                lines.append(f"The person's name is {name}.")
            cand = (context.get("exemplar") or "").strip()
            if cand:
                lines.append(f"Candidate real person to look for in the snippets: {cand}.")
            results = context.get("results") or []
            if results:
                lines += ["", "Web search snippets (the ONLY source for any real person/citation):"]
                for r in results:
                    lines.append(f"- {r.get('text','')} [source: {r.get('source','')}]")
            else:
                lines += [
                    "",
                    "No usable web results — write a clearly illustrative encouragement "
                    "(person=null, source=null); do not invent a named person or citation.",
                ]
            data = await self._chat_json(
                prompts.INSPIRATION_SYSTEM, "\n".join(lines), prompts.INSPIRATION_SCHEMA, 0.6
            )
            return Inspiration.model_validate(data)
        except Exception:
            return await self._fallback.inspiration(context)

    async def compress(self, prior_summary: str, turns: str) -> str:
        try:
            user = (f"Prior summary:\n{prior_summary}\n\n" if prior_summary else "") + f"New turns:\n{turns}"
            data = await self._chat_json(
                prompts.COMPRESS_SYSTEM, user, prompts.COMPRESS_SCHEMA, 0.2,
                model=self.tone_model,  # light model (D6)
            )
            return SummaryResult.model_validate(data).summary
        except Exception:
            return await self._fallback.compress(prior_summary, turns)


# --------------------------------------------------------------------------- #
# Factory
# --------------------------------------------------------------------------- #
async def _ollama_ready(model: str) -> bool:
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.get(f"{OLLAMA_HOST}/api/tags")
            resp.raise_for_status()
            names = {m["name"] for m in resp.json().get("models", [])}
        base = model.split(":")[0]
        return any(n == model or n.split(":")[0] == base for n in names)
    except Exception:
        return False


def _build_cloud() -> "LLMProvider | None":
    """Lazy import so the cloud layer is optional and never imported at load time."""
    from .cloud import build_cloud_provider

    return build_cloud_provider()


async def resolve_provider() -> LLMProvider:
    if LLM_PROVIDER == "mock":
        return MockProvider()
    if LLM_PROVIDER == "ollama":
        return OllamaProvider()
    if LLM_PROVIDER == "cloud":
        # Explicit cloud (prorun/proshare): API keys → local Ollama → mock.
        cloud = _build_cloud()
        if cloud is not None:
            return cloud
        print("[llm] LLM_PROVIDER=cloud but no API keys found — degrading.")
        if await _ollama_ready(LLM_MODEL):
            return OllamaProvider()
        return MockProvider()
    # auto: prefer cloud if any API key is set, else Ollama if pulled, else mock.
    cloud = _build_cloud()
    if cloud is not None:
        return cloud
    if await _ollama_ready(LLM_MODEL):
        return OllamaProvider()
    return MockProvider()
