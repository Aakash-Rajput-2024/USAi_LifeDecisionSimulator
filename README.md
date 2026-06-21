<div align="center">

# 🌸 Live the Path

### An AI decision-support tool that helps you structure **your own reasoning and values** about a high-stakes life decision.

**It never predicts outcomes and never hands you a single “correct” answer — only _best given the weights you set._**

<br/>

<img src="docs/screenshots/10-reckoning.png" alt="The Reckoning — ranking, dominant factor, what-flips-it, and the intuition gap, all computed from the user's own numbers" width="820"/>

<br/>
<sub>The Reckoning screen — every number here came from <b>you</b> or the deterministic math engine, never the LLM.</sub>

<br/><br/>

`Next.js` · `FastAPI` · `local Ollama / free cloud LLMs` · `pure-Python MCDA` · `SQLite` · runs **fully offline**

</div>

---

## The one idea

The product is a **hybrid**: an LLM does the open-ended reasoning a rules engine structurally can’t, and a **deterministic layer does every number.** That split is the core of the product *and* the core of its responsible-AI story.

> The LLM **never** produces a score, weight, or confidence. Every number on screen originates from a user allocation or [`backend/app/mcda.py`](backend/app/mcda.py).

Every query is **routed to a pipeline sized to the stakes** — a 3-question fact check for “what’s for breakfast,” the full deliberation for “should I quit my job,” and a gentle, no-scoring path if someone is in distress. See [`thoughts/routed-pipelines-design.md`](thoughts/routed-pipelines-design.md) for the locked design and [`docs/implementation.md`](docs/implementation.md) for the original single-flow plan the Career pipeline grew from.

---

## See it work

A real run of the **Career** pipeline (mock provider, so it’s deterministic) — from a messy 2 a.m. thought to a decision you own. Full step-by-step walkthrough with every screen is at the [**bottom of this README**](#-a-full-walkthrough).

<table>
  <tr>
    <td width="33%"><img src="docs/screenshots/01-input.png" alt="Decision input"/><br/><sub><b>1. Plant the decision.</b> Messy free text — the way it actually sounds in your head.</sub></td>
    <td width="33%"><img src="docs/screenshots/03-thinking.png" alt="Live reasoning"/><br/><sub><b>2. Watch it think.</b> The model streams its raw reasoning and extracts a route you never named.</sub></td>
    <td width="33%"><img src="docs/screenshots/06-criteria.png" alt="Criteria + hidden factor"/><br/><sub><b>3. Name what matters.</b> You own the criteria — plus one factor you didn’t mention.</sub></td>
  </tr>
  <tr>
    <td width="33%"><img src="docs/screenshots/09-scoring.png" alt="Scoring table"/><br/><sub><b>4. Score each path.</b> Split 100 points per criterion — the trade-off is forced, and yours.</sub></td>
    <td width="33%"><img src="docs/screenshots/11-premortem.png" alt="Pre-mortem"/><br/><sub><b>5. Pre-mortem.</b> It’s two years later and it went badly — the most likely <i>why</i>.</sub></td>
    <td width="33%"><img src="docs/screenshots/14-done.png" alt="The finale"/><br/><sub><b>6. The hinge + one next step.</b> The single assumption it rests on, and what to verify this week.</sub></td>
  </tr>
</table>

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

> The detailed breakdowns of each piece — the three layers, the four pipelines, the six features, and the responsible-AI guardrails — follow below.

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

## Four routed pipelines

A first-hop **router** classifies your opening text and you **confirm the pick** before anything commits. Each pipeline diverges at the *terminal* — only the heavy paths reach the MCDA reckoning.

| Pipeline | For | Shape | Ends in |
|----------|-----|-------|---------|
| **Small** | “what’s for breakfast”, “which laptop” | 3 questions (hard cap) + **live web facts** | pros/cons recap — **no scoring** |
| **Medium** | “which project this month” | short reflection → light MCDA | reckoning + pros/cons |
| **Career** | “quit my job to start a business” | full flow: hero stream → reflection → MCDA → pre-mortem | winner + hinge + pros/cons + journal |
| **Crisis** | severe distress / “no way out” | gentle holding space | support resources — **never scores** |

Cross-cutting machinery is shared (a clean substrate, not four copies):

- **Rolling memory** — a running summary + recent-turns window; each next question is generated *after* your last answer, conditioned on it, so the conversation feels heard.
- **Two-tier escalation** — a deterministic keyword **safety net** (every turn, works offline) plus a **light-model tone bot**. A genuine distress signal **latches** the session into Crisis mid-flow and suppresses scoring — you’re never dropped into “allocate 100 points” while in crisis.
- **Two models** — heavy `LLM_MODEL` for reasoning, light `TONE_MODEL` for the cheap classification roles (router, tone, summary compression).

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

**Prereqs:** Python 3.11 + [`uv`](https://github.com/astral-sh/uv), Node 18+, and (optional but recommended) [Ollama](https://ollama.com) running locally.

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

The backend picks a provider at startup:

| `LLM_PROVIDER` | Behaviour |
|----------------|-----------|
| `auto` (default) | Cloud if any API key is set, else Ollama if `qwen3:8b` is pulled, else mock |
| `ollama` | Force the local reasoning model |
| `mock` | Deterministic, instant, always-valid responses — **bulletproof for live demos** |
| `cloud` | Free hosted API keys with rotation + local fallback (see Pro mode) |

```bash
LLM_PROVIDER=mock ./run.sh     # offline-safe demo (all the screenshots above were captured this way)
LLM_PROVIDER=ollama ./run.sh   # real local model
```

> **All four pipelines complete fully offline** (mock provider + `MockSearch`) — a clone with no Ollama and no search key still runs end to end.

### Pro mode — run on free cloud API keys (no local model needed)

`./prorun.sh` and `./proshare.sh` mirror `run.sh` / `share.sh` but answer from hosted models, so any machine (no GPU, no Ollama) gets real output.

```bash
cp backend/.env.cloud.example backend/.env.cloud   # add ONE key, that's enough
./prorun.sh        # cloud → local Ollama → mock
```

Built-in free providers (set any subset in `backend/.env.cloud`, which is **gitignored**): **Groq**, **Google Gemini**, **Cerebras**, **OpenRouter**, **Mistral**, **Together**. A 429/quota error cools that backend down and the next live one takes over; when every cloud backend is spent it drops to local Ollama, then the deterministic mock — so a session never hard-stops.

### Share it with a friend (without disturbing your system)

```bash
./share.sh         # backend stays private on 127.0.0.1; only port 3000 is exposed
```

Hosts the app on your machine for someone else to use — same Wi-Fi via your LAN IP, or anywhere via a temporary `*.trycloudflare.com` tunnel (needs `brew install cloudflared` once). `Ctrl-C` closes everything; nothing about your system is permanently changed.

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
    session.py     # server-side session store (the stateful side of the boundary)
    memory.py      # rolling summary + sliding window + threshold compression
    safety.py      # deterministic Tier-1 crisis keyword net (offline, every turn)
    search.py      # Small-pipeline web retrieval + MockSearch
    steps.py       # the step protocol + turn orchestrator
    cloud.py       # multi-provider cloud client with rotation + fallback
    pipelines/     # small · medium · career · crisis  (scored.py = shared engine)
  tests/           # test_mcda.py + test_pipelines.py + test_cloud.py + test_flow_extras.py
frontend/
  app/page.tsx     # step-renderer: drives the session, renders each typed Step
  components/       # Name · Input · Confirm · Thinking · Question · Future · Criteria ·
                    #   ProsCons · Reckoning · Premortem · LockIn · Story · Done · Crisis
  lib/              # api client (session + SSE), Step types, theme palettes
run.sh · share.sh · prorun.sh · proshare.sh
docs/
  implementation.md          # the original single-flow plan (→ the Career pipeline)
  screenshots/               # the UI gallery used in this README
  hackathon/                 # submission writeups + the challenge briefs
thoughts/
  routed-pipelines-design.md # the locked design this was built from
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

## 🚶 A full walkthrough

The complete **Career** pipeline, screen by screen — the exact run captured above (mock provider, name “Aakash”, the classic *drop / compromised college / partial drop* dilemma).

**1 · Plant the decision.** Write it the way it sounds in your head. The trust chips state the contract up front: *the AI never assigns your values; every number is yours or the math’s.*

![Input](docs/screenshots/01-input.png)

**2 · How big is this, really?** The router reads the stakes and **suggests** a depth — but you decide. (A big decision given the 3-question treatment is the dangerous misroute, so you can always dial it up.)

![Confirm](docs/screenshots/02-confirm.png)

**3 · Watch it think.** The hero hop streams its raw reasoning live, extracts *the decision underneath*, lists the paths you named — and offers one you didn’t (**defer a year, with a plan**), never forced.

![Thinking](docs/screenshots/03-thinking.png)

**4 · Sit with each path.** One adaptive question at a time, each generated *after* your last answer so it feels heard.

![Question](docs/screenshots/04-question.png)

**5 · Picture it.** Before naming what matters, you write an ordinary Tuesday a year into your leading path — *the AI won’t imagine it for you.* Your own words feed the criteria.

![Future](docs/screenshots/05-future.png)

**6 · Name what matters.** The AI proposes criteria from your own words — but you own the list (rename, cut, add). Then the **hidden factor (#1)**: *“Social comparison / FOMO — include it?”* Your call.

![Criteria](docs/screenshots/06-criteria.png)

**7 · Laid out side by side.** The trade-offs as you described them — *no winner is being handed to you.*

![Paths](docs/screenshots/07-paths.png)

**8 · Weigh what you value.** One head-to-head at a time (“Security vs Growth — which matters more?”), with a live running tally of your weights.

![Weighing](docs/screenshots/08-weighing.png)

**9 · Score each path.** For every criterion, split 100 points across the paths. It forces the trade-off — and every number here is yours. (`⚡ example` pre-fills a sample allocation.)

![Scoring](docs/screenshots/09-scoring.png)

**10 · The Reckoning.** Now the deterministic layer speaks: the ranking, **your dominant factor**, **what would flip your decision (#2)** — *“move ~10 points from Belonging toward Autonomy and the full drop overtakes.”* And the **intuition gap (#5)**: your weights point one way, your gut leaned another — what does your gut encode that you haven’t put into a number yet?

![Reckoning](docs/screenshots/10-reckoning.png)

**11 · Pre-mortem (#3).** It’s two years later and the leading route went badly — the 2–3 most likely reasons, and the early sign to watch for *now*. Prospective hindsight, advisory only — it never touches the math.

![Pre-mortem](docs/screenshots/11-premortem.png)

**12 · The moment to commit.** See the worst case one last time, then choose with clear eyes. *Nothing is decided for you.*

![Lock in](docs/screenshots/12-lockin.png)

**13 · You’re in good company.** A brief affirmation — others have stood exactly here and chosen this — before the close.

![Affirmation](docs/screenshots/13-affirmation.png)

**14 · The hinge + one next step.** The winner is shown as *an input, not a verdict*: **the single assumption it rests on**, and one concrete thing to verify this week. Saved to your decision journal with a revisit nudge. **No “correct answer” was ever shown.**

![Done](docs/screenshots/14-done.png)
