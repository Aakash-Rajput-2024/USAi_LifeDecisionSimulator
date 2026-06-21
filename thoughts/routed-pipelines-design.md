# Final Design — "Live the Path" → Routed Decision Pipelines

> Supersedes the one-size-fits-all flow in `implementation.md`. Every contested choice below was
> resolved in a grilling session (D1–D12). This document is executable: a teammate can build from it
> without re-deciding anything. It preserves the R2 invariant, the `WeightDuel`/constant-sum reckoning,
> the auto provider resolution, and the offline mock path — and layers routing, statefulness, adaptive
> questioning, a tone bot, and tools on top.

---

## 0. Decisions Ledger (locked)

| # | Decision | Resolution | Why |
|---|----------|------------|-----|
| D1 | Do all pipelines share one terminal? | **No — pipelines diverge at the terminal.** Career → full MCDA; Medium → light MCDA; Small → pros/cons + web facts (no scoring); Crisis → reflection + resources (no scoring) | Router's job collapses to "pick terminal + budget + tone." R2 becomes *trivially* safe for Small/Crisis (no numbers exist to corrupt) |
| D2 | Where does session state live? | **Server-side session store** (`dict[str, Session]`, in-memory). `/api/score` stays **pure & stateless** | The stateful-conversation vs. pure-math split *is* the R2 boundary made physical |
| D3 | One parameterized engine or distinct pipelines? | **Four distinct pipeline modules** | Small (web search, 3Q) and Crisis (no scoring, gentle) are different enough that one loop would be a forced abstraction |
| D4 | Distinct how far down? | **Distinct orchestrations over a shared substrate** | Memory, tone, provider+repair, prompts stay single-copy; only the *sequence + terminal + tools + tone* differ |
| D5 | Rolling-memory mechanic | **`compressed_summary` + `recent_raw_window`; compress only on threshold** | ~1 LLM call/answer; "feels heard" from verbatim recent turns; item 5's two-transcript split falls out for free |
| D6 | Tone-detection model | **Separate light model** (`TONE_MODEL`); router runs on it too. Deterministic keyword net underneath as an offline safety floor | "Live" without taxing the 8B; classification roles don't need the heavy model; crisis detection must survive offline |
| D7 | Crisis escalation effect | **Hard re-route** — latches, re-dispatches to `crisis.py`, carries shared memory, **suppresses scoring** | Never drop a distressed user into a 100-point allocation. Cheap only because D4 made memory cross-pipeline |
| D8 | Who drives the conversation? | **Backend = step-server**; frontend = thin renderer keyed by `step.type`. Hero hop stays SSE | Adaptive variable-length questioning means the frontend *cannot* know what comes next |
| D9 | Web-search mechanism | **Backend-orchestrated retrieval**, not agentic tool-calling. Pluggable `search.py` + `MockSearch`. Numbers shown as facts-with-provenance, never scored | 8B tool-calling is fragile; per-role tool scoping at the *module* level satisfies item 9 without the risk |
| D10 | Misroute recovery | **Entry-time confirmation** of the detected pipeline; **Crisis is the only automatic mid-flow re-route**. Budgets: Small 3 (hard), Medium 4–6, Career 6–9 (soft, early-stop) | A low-side misroute (big decision → 3 questions) is the dangerous direction; confirmation is a responsible-AI win |
| D11 | Pros/cons recap (item 6) | **Shared closing frame for Small/Medium/Career; Crisis skips it.** Content derived per pipeline — Small from answers+facts, Medium/Career **from the user's own criteria+scores** (LLM only phrases) | For scored pipelines it's R2-clean (reads the user's numbers, invents none) and de-verdict-ifies the result |
| D12 | Offline mock fidelity | **Flagship-rich, others-functional.** Most offline burden is deterministic anyway; only router/next-question/pros-cons are mocked-LLM | A clean clone completes *every* pipeline offline; richness is the only effort dial |

---

## 1. Architecture

Three original layers survive. A **stateful conversational substrate** is inserted between the LLM
layer and the frontend; the deterministic layer is untouched.

```
┌──────────────────────────────────────────────────────────────────────────┐
│ FRONTEND (Next.js) — thin step-renderer.  Holds session_id only.           │
│   POST /api/turn {session_id, answer}  →  renders the returned Step by type │
└───────────────────────────────┬────────────────────────────────────────────┘
                                 │  typed Step envelopes  (+ SSE for hero hop)
                                 ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ CONVERSATIONAL SUBSTRATE (FastAPI, server-side state)                       │
│   router.py    classify opening text → pipeline (light model + keyword net) │
│   session.py   Session store: pipeline, budget, summary, window, raw, flag  │
│   memory.py    rolling summary + sliding window + threshold compression     │
│   tone.py      tone bot (light model) + escalation decision                 │
│   safety.py    deterministic crisis keyword net (Tier-1, always-on, offline)│
│   search.py    web retrieval provider + MockSearch (Small only)             │
│   steps.py     Step envelope types + turn dispatch                          │
│   pipelines/   small · medium · career · crisis  (each: next_step(session)) │
└───────────────┬───────────────────────────────────────────┬────────────────┘
                │ text/labels only (R2)                       │ user numbers only
                ▼                                             ▼
┌─────────────────────────────────────┐   ┌──────────────────────────────────┐
│ LLM LAYER (llm.py, two models)       │   │ DETERMINISTIC LAYER (mcda.py)     │
│  heavy LLM_MODEL: hero, criteria,    │   │  PURE. score/winner/dominant/     │
│   gut, premortem, assumption,        │   │  sensitivity. Never sees a session│
│   next-question, pros/cons           │   │  or the LLM. Unit-tested.         │
│  light TONE_MODEL: router, tone,     │   │  Reached via mcda.report() from   │
│   summary-compression                │   │  the turn handler AND /api/score. │
└─────────────────────────────────────┘   └──────────────────────────────────┘
```

**The R2 boundary is now physical:** everything left of the math layer produces text/labels; every
number originates from a user allocation (`/api/score` path) or a retrieval tool (Small facts, never
scored). No LLM number ever reaches a score.

---

## 2. Module Map

| File | Status | Responsibility |
|------|--------|----------------|
| `app/main.py` | **changed** | Endpoints: `session/start`, `session/confirm`, `hero` (SSE), `turn`, `score` (pure), `journal` |
| `app/router.py` | **new** | Classify opening text → `{pipeline, budget, tone, terminal}` (light model + keyword net) |
| `app/session.py` | **new** | `Session` dataclass + in-memory `dict[str, Session]` store |
| `app/memory.py` | **new** | Rolling `summary` + `window`; `compress()` on threshold (light model) |
| `app/tone.py` | **new** | Tone bot (light model): per-turn read + session-end read; raises escalation |
| `app/safety.py` | **new** | Deterministic high-severity keyword net (Tier-1). Pure, offline, no LLM |
| `app/search.py` | **new** | `SearchProvider` interface + Tavily/Brave + `MockSearch`. Key server-side only |
| `app/steps.py` | **new** | `Step` envelope types + `advance(session, answer) -> Step` dispatch |
| `app/pipelines/base.py` | **new** | Shared `Pipeline` protocol: `first_step()`, `next_step(session, answer)` |
| `app/pipelines/{small,medium,career,crisis}.py` | **new** | The four distinct orchestrations |
| `app/llm.py` | **changed** | Two-model support (`model=` override); new roles: `route`, `tone`, `next_question`, `pros_cons`, `compress` |
| `app/prompts.py` | **changed** | + router, tone, per-pipeline question, pros/cons, crisis prompts (keep HOP_A..F) |
| `app/schemas.py` | **changed** | + `RouteDecision`, `ToneRead`, `NextQuestion`, `ProsCons`, `CrisisStep` |
| `app/mcda.py` | **unchanged** | Pure math. Still the only place numbers are computed |
| `app/db.py` | **unchanged** | Journal write/list |

Frontend: `app/page.tsx` (phase-machine → session + step loop), new `StepRenderer.tsx`,
`ConfirmPipeline.tsx`, `FactsScreen.tsx`, `ProsConsScreen.tsx`, `CrisisScreen.tsx`; existing
`ExploreScreen`/`ReckoningScreen`(`WeightDuel`)/`PremortemScreen` become step renderers; `lib/api.ts`
gains the `turn()` loop; `lib/types.ts` gains `Step`.

---

## 3. Session & Memory Model

```python
@dataclass
class Turn:
    role: str       # "assistant" (question) | "user" (answer)
    text: str
    route_id: str | None = None

@dataclass
class Session:
    id: str
    pipeline: str            # small | medium | career | crisis
    confirmed: bool          # entry confirmation passed?
    budget: int              # target (soft) or cap (Small=3 hard)
    asked: int               # questions asked so far
    escalated: bool          # latched Crisis flag (D7) — never un-set
    # --- two transcripts (item 5) ---
    summary: str             # compressed older turns        ┐ summary loop (memory.py)
    window: list[Turn]       # recent verbatim turns         ┘
    raw: list[Turn]          # full, never trimmed           → tone loop (tone.py)
    # --- decision artefacts (scored pipelines) ---
    decision: str = ""
    routes: list[dict] = field(default_factory=list)
    criteria: list[dict] = field(default_factory=list)
    weights: dict = field(default_factory=dict)
    scores: dict = field(default_factory=dict)
    report: dict | None = None      # last mcda.report() result
    tone_reads: list[dict] = field(default_factory=list)
```

**Memory contract (D5):**
- Every answer **appends** a `Turn` to both `window` and `raw` (free, no LLM).
- The next-question prompt is conditioned on **`summary + window`** → always feels heard from verbatim
  recent turns.
- When `window` exceeds `WINDOW_THRESHOLD` chars/tokens, `memory.compress()` (light model) folds the
  oldest turns into `summary` and trims `window`. **Occasional, not per-turn.**
- `raw` is never compressed — it is the tone transcript.

---

## 4. Step Protocol (D8)

The turn loop is the spine. `POST /api/turn {session_id, answer}` runs, in order:

1. append answer to `window` + `raw`
2. `safety.scan(answer)` (Tier-1, deterministic) — trip ⇒ escalate
3. `tone.maybe_read(session)` (light model, on cadence) — may escalate
4. if `escalated` and `pipeline != crisis` ⇒ **re-route**: `pipeline = "crisis"` (latched, D7)
5. `memory.maybe_compress(session)`
6. dispatch to `pipelines[session.pipeline].next_step(session, answer)` → returns a **Step**

```ts
type Step =
  | { type: "confirm_pipeline"; detected: Pipeline; alternatives: Pipeline[] }
  | { type: "question";  text: string; route_id?: string; progress: {asked:number; budget:number} }
  | { type: "criteria_review"; criteria: Criterion[]; hidden_factor?: HiddenFactor }   // Career/Medium
  | { type: "scoring"; routes: Route[]; criteria: Criterion[] }                         // → WeightDuel + constant-sum
  | { type: "facts";   claims: {text:string; source:string}[] }                         // Small (web, provenance)
  | { type: "pros_cons"; options: {label:string; pros:string[]; cons:string[]}[]; question:string } // item 6
  | { type: "premortem"; failure_modes: FailureMode[] }                                 // Career only
  | { type: "resources"; message:string; resources:{label:string; href:string}[] }      // Crisis
  | { type: "done"; journal_id?: string };
```

**Hero hop is the one SSE exception:** `GET /api/session/{id}/hero` streams `think`/`stage`/`result`
exactly as today (`stream_hero`), used by Career/Medium right after confirmation. Everything else is
the request/response step loop.

---

## 5. Router & Entry Confirmation (D1, D10)

`POST /api/session/start {text}`:
1. `safety.scan(text)` — immediate Crisis trip possible on turn 0.
2. `router.classify(text)` (light model, low temp, `think:false`, short JSON) → `RouteDecision`.
3. Create `Session` (`confirmed=False`), return `{session_id, detected, alternatives}` →
   frontend renders a **`confirm_pipeline`** step.

`POST /api/session/confirm {session_id, pipeline}` → set `confirmed`, set `budget` from the (possibly
user-corrected) pipeline, return the pipeline's `first_step()`. For Career/Medium that first step tells
the frontend to open the **hero SSE**; for Small it's the first probe; for Crisis a gentle opener.

```python
class RouteDecision(BaseModel):
    pipeline: Literal["small","medium","career","crisis"]
    budget: int
    rationale: str   # shown in the confirm step; text only
```

---

## 6. The Four Pipelines

Each module implements `first_step()` and `next_step(session, answer) -> Step`, reads/writes the shared
`Session`, and uses only its scoped tools.

### 6.1 `career.py` — full MCDA (the existing flow, preserved)
- **Entry:** hero SSE (decision + routes + streamed `<think>`) → reuses `HOP_A`.
- **Questioning (now adaptive, D5/item 4):** per-route reflective probes, but each next question is
  **generated after the previous answer** from `summary + window` (replaces today's hard-coded Hop B
  templates). Soft budget 6–9, early-stop when "enough."
- **Terminal:** `criteria_review` (Hop C + hidden factor) → `scoring` (`WeightDuel` + constant-sum) →
  `mcda.report` → `premortem` (Hop E) → assumption (Hop F) → **`pros_cons` closing frame** → journal → `done`.
- **Tools:** none. **Model:** heavy.

### 6.2 `medium.py` — light MCDA
- Same shape as Career, **lighter**: fewer criteria, soft budget 4–6, **skip premortem**.
- Terminal: `criteria_review` → `scoring` → report → `pros_cons` → journal → `done`.

### 6.3 `small.py` — facts + pros/cons, **no scoring**
- **Hard cap 3 questions.** Probes *why* the user leans each way.
- When a factual lookup would help, the **backend** calls `search.search(query)` (D9), returns a
  **`facts`** step (claims + source), never letting the model re-type the numbers.
- **Terminal:** `pros_cons` (synthesized from the 3 answers + facts) → `done`. No `mcda.py`, no journal-as-decision.
- **Tools:** `search` (module-scoped). **Model:** heavy for probes/pros-cons; search is non-LLM.

### 6.4 `crisis.py` — reflection + resources, **no scoring, no verdict**
- Maximum sensitivity, no harsh statements. Either entered by the router or **re-routed into** (D7),
  in which case it reads the existing `summary + raw` and acknowledges what was said ("we've been
  weighing X — let's slow down") instead of restarting.
- **Terminal:** `resources` + "pause or keep talking?" Never `pros_cons`, never `scoring`.
- **Tools:** none. **Model:** heavy (gentle phrasing matters), tone bot light.

---

## 7. Tone Bot & Escalation (D6, D7 / items 2, 7)

**Two-tier detection:**
- **Tier 1 — `safety.py`, deterministic, every turn, offline.** Curated high-severity markers. Instant.
  A *safety floor*, not an optimization — catches crisis even when no model is up.
- **Tier 2 — `tone.py`, light model, on cadence + at session end.** Nuanced read (flat affect, creeping
  hopelessness) → can raise the flag; produces the end-of-session tone read (item 7's first job).

**Escalation is latched and re-routing (D7):** once `escalated=True`, `pipeline` is set to `crisis`
for the rest of the session; it never de-escalates. The scoring terminal is suppressed; shared memory
carries over so Crisis continues, not restarts.

```python
class ToneRead(BaseModel):
    severity: Literal["calm","tense","distress","crisis"]
    signals: list[str]     # text only
    escalate: bool
```

---

## 8. Two-Model Strategy (D6)

| Role | Model | Why |
|------|-------|-----|
| hero, criteria, gut, premortem, assumption, **next-question**, **pros/cons** | **heavy** `LLM_MODEL` (qwen3:8b) | deep reasoning / the payoff text |
| **router**, **tone bot**, **summary compression** | **light** `TONE_MODEL` (qwen3:1.7b / llama3.2:3b) | cheap classification + compression; can run near-every-turn |

Both env-configurable (deployment repoints them — light → a hosted small model later). Implemented as a
`model=` override on `OllamaProvider._chat_json`; `resolve_provider()` still auto-picks Ollama-vs-mock and
verifies **both** models are present (else that role degrades to mock).

---

## 9. R2 Invariant Audit (every new surface)

| Surface | Emits | Reaches a score? |
|---------|-------|------------------|
| router / tone / next-question / pros-cons / premortem / assumption | text & labels | **No** |
| web search (Small) | numbers, **from the tool** | **No** — Small has no scoring terminal; shown as facts-with-provenance |
| Medium/Career pros-cons | "strong on X / weak on Y" | **No** — *derived from the user's own constant-sum scores*; LLM only phrases |
| `mcda.report` (via `/api/score` and the turn handler) | the only computed numbers | inputs are **user allocations only** |

The deterministic layer never sees a session or an LLM. Backend stays private (127.0.0.1); search key
lives server-side in `.env`, never sent to the frontend.

---

## 10. Endpoint Surface

| Method · Path | Stateful? | Purpose |
|---|---|---|
| `POST /api/session/start` | creates session | router + keyword net → `confirm_pipeline` step |
| `POST /api/session/confirm` | session | commit pipeline, return `first_step()` |
| `GET  /api/session/{id}/hero` (SSE) | session | streamed hero thinking (Career/Medium) |
| `POST /api/turn` | session | **the loop**: memory + tone + escalation + `next_step` |
| `POST /api/score` | **pure** | live MCDA re-render (#4) + commit; calls `mcda.report` |
| `POST /api/journal` · `GET /api/journal` | journal | unchanged |

`/api/score` stays stateless so `mcda.py` remains unit-testable and the values-weighting view (#4) can
re-rank instantly on every weight change without advancing the session.

---

## 11. Offline / Mock Strategy (D12)

Most of "offline" is already deterministic: summary compression (truncate/concat), crisis detection
(keyword net), search (`MockSearch`), MCDA, pros-cons-from-scores. The only **mocked-LLM** pieces:
- **router** → extend `_is_flagship` into keyword classification (breakfast/buy/which → Small; crisis
  words → Crisis; else Career/Medium);
- **next-question** → canned per-pipeline question pools; **flagship Career = a scripted coherent
  dialogue tree** so a no-Ollama clone still sees the polished demo;
- **pros-cons / tone** → templated.

Result: a clean clone with **no Ollama and no search key completes a full session in every pipeline**.
Degrade gracefully, never hard-fail.

---

## 12. Mapping to the 10 Requirements

| Item | Where it lands |
|---|---|
| 1 Query router (Small cap 3 + web search + probe why) | §5 router, §6.3 small, §11 search |
| 2 Mid-flow escalation flag | §7 (latched re-route, D7) |
| 3 Rolling memory + compression | §3 memory, D5 |
| 4 Adaptive sequential questioning | §6.1 (per-turn next-question on `summary+window`) |
| 5 Two transcripts | §3 (`window`/`summary` vs `raw`) |
| 6 End-of-session pros/cons + "does this help?" | §6 terminals, D11 |
| 7 Separate tone bot | §7 `tone.py`, own model/prompt/schema |
| 8 All prompts in prompts.py | §2 (router/tone/per-pipeline prompts colocated, HOP_* kept) |
| 9 Per-LLM tools + modular | §2 modules, §6 module-scoped tools, D9 |
| 10 GitHub-shareable | §11 offline + updated README/.env (Phase 7) |

---

## 13. Build Sequence (runnable at every step, R2 preserved)

The scariest piece is the **step-protocol inversion** — prove it on the known-good Career flow first.

- **Phase 0 — scaffolding.** `session.py`, `memory.py`, two-model `llm.py`. No behavior change.
- **Phase 1 — step protocol.** Wrap the *existing* Career flow in `/api/turn` + frontend `StepRenderer`.
  Career works end-to-end via the new protocol (highest-risk refactor, done on the good flow). ⚠️
- **Phase 2 — router + entry confirm + `safety.py`.** Default to Career, then enable routing.
- **Phase 3 — adaptive questioning.** Replace hard-coded Hop B with next-question generation + memory.
- **Phase 4 — tone bot + Crisis re-route.** `tone.py`, escalation, `crisis.py`.
- **Phase 5 — Small + `search.py` + `MockSearch`.**
- **Phase 6 — Medium + the `pros_cons` closing frame** across Small/Medium/Career.
- **Phase 7 — mock fidelity (flagship-rich), README/.env, full offline verification.**

**Verify each phase:** existing endpoints/phases still work; `pytest` on `mcda.py` green; `tsc` clean;
the **mock path completes a full session in every pipeline**; backend never exposed; no LLM number reaches a score.

---

## 14. Risks & Open Questions

- **R-A · Step-protocol refactor (Phase 1)** is the biggest single risk — the whole frontend stops being
  a phase machine. Mitigation: do it first, on Career only, before any routing exists.
- **R-B · Adaptive questioning latency** — 1 heavy-model call per answer on local 8B. Mitigation: stream
  the question token-by-token (reuse the SSE think beat) so the wait reads as "thinking," not "frozen."
- **R-C · Tone-model false positives** — over-eager escalation yanks normal sessions into Crisis.
  Mitigation: Tier-1 net is high-precision/curated; Tier-2 escalation needs `severity ∈ {distress,crisis}`,
  not `tense`. Tune cadence.
- **R-D · Small's "no journal"** — confirm Small decisions are genuinely not journaled, or add a
  lightweight note-only entry. *(Open — defaulting to no journal per D1.)*
- **R-E · In-memory sessions lost on restart** — accepted (D2, localhost demo). Optional SQLite-backed
  session store is a later swap behind the same `session.py` interface.
