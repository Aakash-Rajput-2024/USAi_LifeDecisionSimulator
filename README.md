# Live the Path

> An AI decision-support tool that helps you **structure your own reasoning and
> values** about a high-stakes life decision. It never predicts outcomes and
> never surfaces a single "correct" answer — only **_best given the weights you
> set._**

The product is a hybrid: an LLM does the open-ended reasoning a rules engine
structurally can't, and a deterministic layer does **every number**. That split
is the core of the product *and* the core of its responsible-AI story.

Every query is **routed to a pipeline sized to the stakes** — a 3-question fact
check for "what's for breakfast," the full deliberation for "should I quit my
job," and a gentle, no-scoring path if someone is in distress. See
[`thoughts/routed-pipelines-design.md`](./thoughts/routed-pipelines-design.md)
for the locked design; [`implementation.md`](./implementation.md) is the original
single-flow plan the Career pipeline grew from.

---

## The three layers

```
LLM LAYER  (qwen3:8b, local via Ollama)        — language, never numbers
  • extracts the real decision + challenges the framing   (Hop A, streamed)
  • constructs routes you named AND ones you didn't        (Hop A)
  • distills 4–6 criteria + surfaces a hidden factor (#1)  (Hop C)
  • infers your gut-pull as a *hypothesis* (#5)            (Hop D)
  • generates a winning-route pre-mortem (#3, advisory)    (Hop E)
  • PHRASES the deterministic assumption in plain words    (Hop F)
        │  strict JSON only (schema-validated, retry/repair)
        ▼
HUMAN-IN-THE-LOOP LOCK  (you, on the Reckoning screen)
  • approve / edit / rename the criteria
  • distribute 100 pts across routes per criterion (scores)
  • distribute 100 pts across criteria (weights)
  • confirm or correct your inferred gut-pull
        │  numbers
        ▼
DETERMINISTIC LAYER  (pure Python, unit-tested, no LLM)
  • weighted-sum MCDA score per route
  • winner = argmax; dominant factor = largest contribution
  • sensitivity: closed-form pairwise "what flips it" (#2)
  • live values-weighting re-render (#4)
  • intuition-vs-stated gap = compare(gut, winner) (#5)
  • decision journal (#6)
```

The LLM **never** produces a score, weight, or confidence. Every number on
screen originates from a user allocation or `backend/app/mcda.py`.

## Four routed pipelines

A first-hop **router** classifies your opening text and you **confirm the pick**
before anything commits. Each pipeline diverges at the *terminal* — only the
heavy paths reach the MCDA reckoning above.

| Pipeline | For | Shape | Ends in |
|----------|-----|-------|---------|
| **Small** | "what's for breakfast", "which laptop" | 3 questions (hard cap) + **live web facts** | pros/cons recap — **no scoring** |
| **Medium** | "which project this month" | short reflection → light MCDA | reckoning + pros/cons |
| **Career** | "quit my job to start a business" | full flow: hero stream → reflection → MCDA → pre-mortem | winner + hinge + pros/cons + journal |
| **Crisis** | severe distress / "no way out" | gentle holding space | support resources — **never scores** |

Cross-cutting machinery is shared (a clean substrate, not four copies):

- **Rolling memory** — a running summary + recent-turns window; each next
  question is generated *after* your last answer, conditioned on it, so the
  conversation feels heard. Compresses only past a threshold.
- **Two-tier escalation** — a deterministic keyword **safety net** (every turn,
  works offline) plus a **light-model tone bot** (`TONE_MODEL`). A genuine
  distress signal **latches** the session into Crisis mid-flow and suppresses
  scoring — you're never dropped into "allocate 100 points" while in crisis.
- **Two models** — heavy `LLM_MODEL` for reasoning, light `TONE_MODEL` for the
  cheap classification roles (router, tone, summary compression).
- **R2 everywhere** — Small's web-search numbers are shown as
  facts-with-provenance and never scored; Medium/Career pros/cons are *derived
  from your own allocations* (the LLM only phrases them). No LLM number ever
  reaches a score.

## The 6 signature features

| # | Feature | Lives in | File |
|---|---------|----------|------|
| 1 | Hidden-factor surfacing | LLM (Hop C) | `llm.py`, `CriteriaScreen.tsx` |
| 2 | "What flips your decision" | Deterministic | `mcda.py::sensitivity` |
| 3 | AI pre-mortem (winning route) | LLM (Hop E) | `llm.py`, `PremortemScreen.tsx` |
| 4 | Values-weighting view | Deterministic, live | `ReckoningScreen.tsx` |
| 5 | Intuition-vs-stated gap | LLM-infer → user-confirm → compare | `llm.py`, `ReckoningScreen.tsx` |
| 6 | Decision journal | Deterministic + SQLite | `db.py`, `DoneScreen.tsx` |

---

## Quickstart

**Prereqs:** Python 3.11 + [`uv`](https://github.com/astral-sh/uv), Node 18+,
and (optional but recommended) [Ollama](https://ollama.com) running locally.

```bash
# one-time: pull the local reasoning model (emits real <think> blocks)
ollama pull qwen3:8b

# run everything
./run.sh
# → UI    http://localhost:3000
# → API   http://localhost:8000/api/health
```

`run.sh` creates the Python venv, installs both stacks on first run, and starts
the backend (:8000) and frontend (:3000) together.

### Provider modes

The backend picks a provider at startup:

| `LLM_PROVIDER` | Behaviour |
|----------------|-----------|
| `auto` (default) | Cloud if any API key is set, else Ollama if `qwen3:8b` is pulled, else mock |
| `ollama` | Force the local reasoning model |
| `mock` | Deterministic, instant, always-valid responses — **bulletproof for live demos** |
| `cloud` | Free hosted API keys with rotation + local fallback (see Pro mode) |

```bash
LLM_PROVIDER=mock ./run.sh     # offline-safe demo
LLM_PROVIDER=ollama ./run.sh   # real local model
```

### Pro mode — run on free cloud API keys (no local model needed)

`./prorun.sh` and `./proshare.sh` mirror `run.sh` / `share.sh` but answer from
hosted models, so any machine (no GPU, no Ollama) gets real output.

```bash
cp backend/.env.cloud.example backend/.env.cloud   # add ONE key, that's enough
./prorun.sh        # cloud → local Ollama → mock
./proshare.sh      # same, in share mode (backend stays private)
```

Built-in free providers — set any subset in `backend/.env.cloud` (gitignored):
**Groq**, **Google Gemini**, **Cerebras**, **OpenRouter**, **Mistral**, **Together**.
Robust against exhaustion by design:

- **Rotation** — a 429/quota error cools that backend down (honouring `Retry-After`)
  and the next live one takes over; a bad key (401/403) backs off for 30 min.
- **Multiply a free tier** — give one provider several comma-separated keys
  (`GROQ_API_KEY=key_a,key_b`) to round-robin across accounts.
- **Fallback** — when every cloud backend is spent, it drops to local Ollama, then
  to the deterministic mock. The chain is `cloud → ollama → mock`, so a session
  never hard-stops.

Even in `ollama` mode, every hop falls back to the mock on any error/timeout, so
a flaky model never hard-stops the flow. **All four pipelines complete fully
offline** (mock provider + `MockSearch`) — a clone with no Ollama and no search
key still runs end to end (router, tone, adaptive questions, facts, pros/cons all
have deterministic stand-ins).

Optional, for a fuller setup (see `backend/.env.example`):

```bash
ollama pull qwen3:1.7b   # TONE_MODEL — light router/tone/compression model
export TAVILY_API_KEY=…   # SEARCH_PROVIDER=auto uses it for Small's live facts
```

### Run manually

```bash
# backend
cd backend && uv venv --python 3.11 .venv && uv pip install -r requirements.txt --python .venv
.venv/bin/python -m uvicorn app.main:app --port 8000

# frontend (new terminal)
cd frontend && npm install && npm run dev
```

---

## Share it with a friend (without disturbing your system)

```bash
./share.sh
```

This hosts the app **on your machine** for someone else to use, the clean way:

- The **backend stays private** — bound to `127.0.0.1`, never exposed. Your
  friend's browser reaches it only through the frontend's same-origin `/api`
  proxy (`frontend/app/api/[...path]/route.ts`).
- **Only port 3000 is exposed.** No router port-forwarding, no permanent
  firewall changes, no system services.

Two ways for them to connect:

| Friend is… | They open | Setup on your side |
|------------|-----------|--------------------|
| On the **same Wi-Fi** | `http://<your-LAN-IP>:3000` (printed by the script) | nothing — zero installs |
| On a **different network** | the `*.trycloudflare.com` link the script prints | `brew install cloudflared` once (removable, no account) |

`share.sh` runs a production build, binds the frontend to all interfaces, and
(if `cloudflared` is present) opens a **temporary** public tunnel — a foreground
process that closes the moment you press `Ctrl-C`. Nothing about your system is
permanently changed.

> Tip: `LLM_PROVIDER=mock ./share.sh` shares the app **without loading the model**
> on your machine — instant and zero GPU/CPU load, ideal if you just want a friend
> to click through the flow.

---

## Tests

The deterministic layer is fully unit-tested — including a **brute-force
cross-check** that the closed-form sensitivity flip really overturns the winner
at δ\* and not below:

```bash
cd backend && .venv/bin/python -m pytest -q
```

---

## Project layout

```
backend/
  app/
    mcda.py        # deterministic MCDA + closed-form sensitivity (no LLM) — UNCHANGED
    llm.py         # two-model providers (heavy + light), schema-validate + retry/repair
    prompts.py     # all system prompts + JSON schemas (Hops + router/tone/nextq/proscons/crisis)
    schemas.py     # Pydantic contracts
    db.py          # SQLite decision journal
    main.py        # FastAPI: session/start · confirm · hero(SSE) · turn · /score · journal
    router.py      # first-hop classifier → pipeline + budget (D1, D10)
    session.py     # server-side session store (the stateful side of the R2 boundary)
    memory.py      # rolling summary + sliding window + threshold compression (D5)
    safety.py      # deterministic Tier-1 crisis keyword net (offline, every turn)
    search.py      # Small-pipeline web retrieval + MockSearch (D9)
    steps.py       # the step protocol + turn orchestrator (record→safety→tone→escalate→dispatch)
    pipelines/     # small · medium · career · crisis  (scored.py = shared Career/Medium engine)
  tests/           # test_mcda.py  +  test_pipelines.py (offline flow for all 4 pipelines)
frontend/
  app/page.tsx     # step-renderer: drives the session, renders each typed Step
  components/       # Input · Confirm · Thinking · Question · Criteria · Reckoning ·
                    #   Premortem · Facts · ProsCons · Crisis · Done
  lib/              # api client (session + SSE), Step types, theme palettes
run.sh
thoughts/routed-pipelines-design.md   # the locked design this was built from
implementation.md                     # the original single-flow plan (→ the Career pipeline)
```

---

## ~90-second demo

1. **Messy input.** Paste: *"idk should I take a drop, go to this compromised
   college, or do a partial drop — everyone's moving on and I feel stuck."*
2. **It thinks, visibly.** The hero hop streams its `<think>` blocks live; stage
   chips light up; it extracts the *real* decision and surfaces a route you
   didn't name (**defer a year**).
3. **It surfaces a hidden factor.** After per-route reflection: *"You didn't
   mention **social comparison / FOMO** — include it?"* Click yes.
4. **The Reckoning.** Hit **⚡ example** to load an allocation, set weights.
   College leads. Drag weight from **security** toward **growth/autonomy** →
   the leader **flips to the drop**, live.
5. **The hinge + pre-mortem.** *"This decision rests on security mattering more
   than growth — moving ~2 points flips it."* And: *"Two years out, if the drop
   went badly, the likeliest reason is drift with no structure."*
6. **Action.** *"This week, verify the one thing it rests on…"* Saved to the
   journal. **No "correct answer" was ever shown.**

---

## Why an LLM beats a rules engine here

- A rules engine **cannot enumerate the decision space** — *what* matters differs
  per person. The LLM extracts the real decision, challenges the framing, and
  constructs alternatives the user never named (#1, #3).
- It **reads affect and language**, not fields — detecting that someone keeps
  circling back to one route (#5) is a genuinely LLM-only move.
- The split is **principled**: the LLM does language; the deterministic layer
  does every number. LLMs are systematically overconfident (reasoning models
  sometimes worse), so numbers are transparent, reproducible, and auditable —
  and you can watch the raw reasoning stream.

## Responsible AI / human-in-the-loop

- **Risk:** false confidence / over-reliance, and LLM priors skewing toward
  conventional "safe" choices.
- **Mitigation:** uncertainty is the centerpiece — never a single recommended
  option; the pre-mortem and "what flips it" guard against premature certainty;
  the winner is always framed *"best given the weights you set,"* shown beside
  the runner-up's closeness and the flip threshold.
- **The lock:** the AI never assigns your values — values aren't inferable from
  population data. You commit every number, approve the criteria, and ratify
  your own gut. The journal honestly does **not** claim the model learns.
```
