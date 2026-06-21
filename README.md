<div align="center">

# 🌸 Raah

<sub>Hindi · **राह** — *the path, the way you take.*</sub>

### An AI decision-support tool that helps you structure **your own reasoning and values** about a high-stakes life decision.

**It never predicts outcomes and never hands you a single “correct” answer — only _best given the weights you set._**

<br/>

<img src="docs/samples/elevated-career-04-reckoning.png" alt="The Reckoning — ranking, dominant factor, what-flips-it, and the intuition gap, all computed from the user's own numbers" width="820"/>

<br/>
<sub>The Reckoning — every number here came from <b>you</b> or the deterministic math engine, never the LLM.</sub>

<br/><br/>

**Team ACOC** — Aakash Rajput · Ayush Kumar Gupta

`Next.js` · `FastAPI` · `local Ollama / free cloud LLMs` · `pure-Python MCDA` · `SQLite` · runs **fully offline**

</div>

---

## The one idea

Raah is a **hybrid**: an LLM does the open-ended reasoning a rules engine structurally can’t, and a **deterministic layer does every number.** That split is the core of the product *and* the core of its responsible-AI story.

> The LLM **never** produces a score, weight, or confidence. Every number on screen originates from a user allocation or [`backend/app/mcda.py`](backend/app/mcda.py).

Every query is **routed to a pipeline sized to the stakes** — a 3-question fact check for “what’s for breakfast,” the full deliberation for “should I quit my job,” and a gentle, no-scoring path if someone is in distress.

---

## Architecture at a glance

<div align="center">
<img src="docs/assets/architecture.svg" alt="Architecture: a messy free-text decision goes into a first-hop LLM router that reads the stakes, then routes to one of four pipelines — Small, Medium, Career, or Crisis." width="100%"/>
</div>

**A hybrid by design.** An LLM does the open-ended reasoning a rules engine structurally can’t — reading messy free text, extracting the *real* decision, challenging the framing, and proposing routes and criteria you never named — while a **deterministic Python layer does every number**. The model never emits a score, weight, or confidence; those originate only from *your* point allocations and the MCDA engine in [`mcda.py`](backend/app/mcda.py). That split is the whole product, and the whole responsible-AI story.

**The flow.** Messy input → a first-hop **LLM router** sizes the stakes (and *you confirm* the pick) → the chosen pipeline elicits what you care about, one adaptive question at a time → on the **Reckoning** screen *you* commit every number → the deterministic layer computes the ranking, your dominant factor, and exactly what would flip it → you leave with the one assumption it rests on and a concrete next step, saved to a decision journal.

**Four pipelines, sized to the stakes.** *Small* (3 questions + live web facts, no scoring) · *Medium* (light reflection → MCDA) · *Career* (the full deliberation) · *Crisis* (gentle support, never scores). A deterministic keyword safety-net plus a light tone model can latch a distressed session into Crisis mid-flow and **suppress all scoring** — you’re never dropped into “allocate 100 points” while in crisis.

**Six signature moves.** ① a *hidden factor* you didn’t mention · ② *“what would flip your decision”* (closed-form sensitivity) · ③ an advisory **pre-mortem** of the leading route · ④ a live **values-weighting** view · ⑤ an **intuition-vs-stated-weights gap** · ⑥ a **decision journal** that honestly never claims the model learns.

**The lock.** The AI proposes; *you* decide. It never assigns your values — you set every weight and score, approve the criteria, and ratify your own gut. The winner is always shown as *“best given the weights you set,”* beside the runner-up’s closeness and the flip threshold — never as a verdict.

---

## The three layers

```
INPUT  →  LLM LAYER  →  HUMAN-IN-THE-LOOP LOCK  →  DETERMINISTIC LAYER  →  OUTPUT
```

```
LLM LAYER  (qwen3:8b local, or a free cloud model)        — language, never numbers
  • extracts the real decision + challenges the framing   (Hop A, streamed live)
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

---

## 🎬 Sample runs

Three real runs (offline mock mode), one per severity tier the router handles — **same engine, different depth.** Each is themed by pipeline (amber / emerald / sky).

### 🌋 Elevated — a life-shaping decision · *Career pipeline*

> *“idk should I take a drop, go to this compromised college, or do a partial drop — everyone’s moving on and I feel stuck.”*

The full deliberation: the model streams its reasoning and surfaces a route you didn’t name, you own the criteria (incl. one you didn’t mention), then the deterministic Reckoning shows the winner **as an input, not a verdict** — with the one assumption it rests on.

<table>
  <tr>
    <td width="33%"><img src="docs/samples/elevated-career-02-thinking.png" alt="watch it think"/><br/><sub><b>Watch it think</b> — extracts the real decision + a route you didn’t name.</sub></td>
    <td width="33%"><img src="docs/samples/elevated-career-03-criteria.png" alt="name what matters"/><br/><sub><b>Name what matters</b> — your criteria, plus a hidden factor.</sub></td>
    <td width="33%"><img src="docs/samples/elevated-career-04-reckoning.png" alt="the reckoning"/><br/><sub><b>The Reckoning</b> — ranking, dominant factor, what flips it.</sub></td>
  </tr>
  <tr>
    <td width="33%"><img src="docs/samples/elevated-career-01-input.png" alt="messy input"/><br/><sub><b>The messy input</b> — the way it sounds in your head.</sub></td>
    <td width="33%"><img src="docs/samples/elevated-career-05-premortem.png" alt="pre-mortem"/><br/><sub><b>Pre-mortem</b> — two years later, if it went badly.</sub></td>
    <td width="33%"><img src="docs/samples/elevated-career-06-done.png" alt="the hinge + next step"/><br/><sub><b>The hinge</b> — the one assumption + a concrete next step.</sub></td>
  </tr>
</table>

### 🍃 Normal — months, not years · *Medium pipeline*

> *“I have three side-project ideas and only my evenings this quarter — which one do I actually commit to?”*

A lighter walk: a short reflection, then straight to the weigh-and-score Reckoning and a pros/cons recap.

<table>
  <tr>
    <td width="33%"><img src="docs/samples/normal-medium-01-input.png" alt="input"/><br/><sub>the decision</sub></td>
    <td width="33%"><img src="docs/samples/normal-medium-02-criteria.png" alt="criteria"/><br/><sub>what matters</sub></td>
    <td width="33%"><img src="docs/samples/normal-medium-04-reckoning.png" alt="reckoning"/><br/><sub>the reckoning (head &amp; gut agree)</sub></td>
  </tr>
</table>

### ☕ Fine — a quick daily call · *Small pipeline (no scoring)*

> *“what should I make for breakfast tomorrow — quick but genuinely healthy?”*

Three questions, **live facts with provenance** (never scored), and a clean pros/cons. No MCDA, no winner — *“nothing was decided for you.”*

<table>
  <tr>
    <td width="33%"><img src="docs/samples/fine-small-02-question.png" alt="quick question"/><br/><sub>a couple of quick questions</sub></td>
    <td width="33%"><img src="docs/samples/fine-small-03-facts.png" alt="facts with provenance"/><br/><sub><b>facts with provenance</b> — never invented, never scored</sub></td>
    <td width="33%"><img src="docs/samples/fine-small-05-done.png" alt="it's your call"/><br/><sub><b>“It’s your call.”</b> — no score, no winner</sub></td>
  </tr>
</table>

---

## Four routed pipelines

| Pipeline | For | Shape | Ends in |
|----------|-----|-------|---------|
| **Small** | “what’s for breakfast”, “which laptop” | 3 questions (hard cap) + **live web facts** | pros/cons recap — **no scoring** |
| **Medium** | “which project this month” | short reflection → light MCDA | reckoning + pros/cons |
| **Career** | “quit my job to start a business” | full flow: hero stream → reflection → MCDA → pre-mortem | winner + hinge + pros/cons + journal |
| **Crisis** | severe distress / “no way out” | gentle holding space | support resources — **never scores** |

## The 6 signature features

| # | Feature | Lives in | File |
|---|---------|----------|------|
| 1 | Hidden-factor surfacing | LLM (Hop C) | `llm.py`, `CriteriaScreen.tsx` |
| 2 | “What flips your decision” | Deterministic | `mcda.py::sensitivity` |
| 3 | AI pre-mortem (winning route) | LLM (Hop E) | `llm.py`, `PremortemScreen.tsx` |
| 4 | Values-weighting view | Deterministic, live | `ReckoningScreen.tsx` |
| 5 | Intuition-vs-stated gap | LLM-infer → user-confirm → compare | `llm.py`, `ReckoningScreen.tsx` |
| 6 | Decision journal | Deterministic + SQLite | `db.py`, `DoneScreen.tsx` |

---

## Quickstart

**Prereqs:** Python 3.11 + [`uv`](https://github.com/astral-sh/uv), Node 18+, and (optional but recommended) [Ollama](https://ollama.com).

```bash
# one-time: pull the local reasoning model (emits real <think> blocks)
ollama pull qwen3:8b

# run everything
./run.sh
# → UI    http://localhost:3000
# → API   http://localhost:8000/api/health
```

`run.sh` creates the Python venv, installs both stacks on first run, and starts the backend (:8000) and frontend (:3000) together.

### Provider modes

| `LLM_PROVIDER` | Behaviour |
|----------------|-----------|
| `auto` (default) | Cloud if any API key is set, else Ollama if `qwen3:8b` is pulled, else mock |
| `ollama` | Force the local reasoning model |
| `mock` | Deterministic, instant, always-valid responses — **bulletproof for live demos** |
| `cloud` | Free hosted API keys with rotation + local fallback (Pro mode) |

```bash
LLM_PROVIDER=mock SEARCH_PROVIDER=mock ./run.sh   # fully offline demo (how the samples above were captured)
LLM_PROVIDER=ollama ./run.sh                       # real local model
```

> **All four pipelines complete fully offline** (mock provider + `MockSearch`) — a clone with no Ollama and no search key still runs end to end.

### Pro mode — free cloud API keys (no local model needed)

`./prorun.sh` and `./proshare.sh` answer from hosted free-tier models with rotation + local fallback:

```bash
cp backend/.env.cloud.example backend/.env.cloud   # add ONE key, that's enough
./prorun.sh        # cloud → ollama → mock
```

Built-in free providers (set any subset in `backend/.env.cloud`, which is **gitignored**): **Groq**, **Google Gemini**, **Cerebras**, **OpenRouter**, **Mistral**, **Together**. A 429/quota error cools that backend down and the next live one takes over; when every cloud backend is spent it drops to local Ollama, then the deterministic mock — so a session never hard-stops.

### Share it with a friend

```bash
./share.sh         # backend stays private on 127.0.0.1; only port 3000 is exposed
```

Same Wi-Fi via your LAN IP, or anywhere via a temporary `*.trycloudflare.com` tunnel (`brew install cloudflared` once). `Ctrl-C` closes everything; nothing about your system is permanently changed.

---

## Tests

The deterministic layer is fully unit-tested — including a **brute-force cross-check** that the closed-form sensitivity flip really overturns the winner at δ\* and not below:

```bash
cd backend && .venv/bin/python -m pytest -q
```

---

## Project layout

```
backend/
  app/
    mcda.py        # deterministic MCDA + closed-form sensitivity (no LLM)
    llm.py         # two-model providers (heavy + light), schema-validate + retry/repair
    prompts.py     # all system prompts + JSON schemas
    schemas.py     # Pydantic contracts
    db.py          # SQLite decision journal
    main.py        # FastAPI: session/start · confirm · hero(SSE) · turn · /score · journal
    router.py      # first-hop classifier → pipeline + budget
    session.py     # server-side session store
    memory.py      # rolling summary + sliding window + threshold compression
    safety.py      # deterministic Tier-1 crisis keyword net (offline, every turn)
    search.py      # Small-pipeline web retrieval + MockSearch
    steps.py       # the step protocol + turn orchestrator
    cloud.py       # multi-provider cloud client with rotation + fallback
    pipelines/     # small · medium · career · crisis  (scored.py = shared engine)
  tests/           # mcda + pipelines + cloud + flow tests
frontend/
  app/page.tsx     # step-renderer: drives the session, renders each typed Step
  components/       # Name · Input · Confirm · Thinking · Question · Future · Criteria ·
                    #   ProsCons · Reckoning · Premortem · LockIn · Story · Done · Crisis
  lib/              # api client (session + SSE), Step types, theme palettes
run.sh · share.sh · prorun.sh · proshare.sh
docs/
  samples/         # the three sample runs above
  assets/          # architecture diagram + ambient artwork
```

---

## Why an LLM beats a rules engine here

- A rules engine **cannot enumerate the decision space** — *what* matters differs per person. The LLM extracts the real decision, challenges the framing, and constructs alternatives the user never named (#1, #3).
- It **reads affect and language**, not fields — detecting that someone keeps circling back to one route (#5) is a genuinely LLM-only move.
- The split is **principled**: the LLM does language; the deterministic layer does every number. LLMs are systematically overconfident, so numbers are transparent, reproducible, and auditable — and you can watch the raw reasoning stream.

## Responsible AI / human-in-the-loop

- **Risk:** false confidence / over-reliance, and LLM priors skewing toward conventional “safe” choices.
- **Mitigation:** uncertainty is the centerpiece — never a single recommended option; the pre-mortem and “what flips it” guard against premature certainty; the winner is always framed *“best given the weights you set,”* shown beside the runner-up’s closeness and the flip threshold.
- **The lock:** the AI never assigns your values — values aren’t inferable from population data. You commit every number, approve the criteria, and ratify your own gut. The journal honestly does **not** claim the model learns.

---

<div align="center">

### Team ACOC

**Aakash Rajput** · **Ayush Kumar Gupta**

<sub>Built for the USAII Global AI Hackathon 2026 · UG “AI for Life &amp; Work” track</sub>

</div>
