# Live the Path — Devpost Submission

> An AI decision-support tool that helps you **structure your own reasoning and
> values** about a high-stakes life decision. It never predicts outcomes and
> never surfaces a single "correct" answer — only **_best given the weights you set._**

---

## 1. Problem & User (Project description)

**The problem.** People facing high-stakes life decisions — quit a job to start
something, take a gap year, choose between two compromised paths — get stuck in
an anxious System-1 loop. They either freeze, or they outsource the choice to
whoever sounds most confident. Generic AI chatbots make this *worse*: they hand
over a confident-sounding "answer" the person can't audit and didn't author.

**The user.** Someone in the middle of a real, value-laden decision who wants to
*think it through and own it* — not be told what to do. e.g. a student weighing a
drop vs. a compromised college vs. a partial drop; a professional weighing
quitting to start a business.

**What it does.** Every query is routed to a pipeline sized to the stakes — a
3-question fact-check for "what's for breakfast," the full deliberation for
"should I quit my job," and a gentle, no-scoring path if someone is in distress.
The heavy path extracts the *real* decision, surfaces routes and factors you
never named, then hands you a transparent, auditable ranking that is **yours** —
with the single assumption it rests on flagged, and one concrete next step.

---

## 2. AI Architecture — what goes in, what comes out

A hybrid by design: the **LLM does the open-ended reasoning a rules engine
structurally can't**, and a **deterministic layer does every number.** That split
is the core of the product *and* the core of its responsible-AI story.

```
INPUT  →  LLM LAYER  →  HUMAN-IN-THE-LOOP LOCK  →  DETERMINISTIC LAYER  →  OUTPUT
```

**In:** messy free-text describing the decision, plus the user's own point
allocations on the Reckoning screen.

**Out of the LLM (language only — never a number):**
- the extracted real decision + a challenge to the framing
- routes the user named **and** ones they didn't
- 4–6 candidate criteria + one hidden factor they didn't mention
- a gut-pull *hypothesis* (which route they're emotionally leaning toward)
- an advisory, winning-route pre-mortem
- plain-language phrasing of the deterministic assumption

**Out of the deterministic layer (every number — pure Python, unit-tested):**
- weighted-sum MCDA score per route; winner = argmax; dominant factor
- sensitivity: closed-form "what would flip your decision" threshold
- live values-weighting re-render; intuition-vs-stated gap; decision journal

> **The headline rule:** the LLM never produces a score, weight, or confidence.
> Every number on screen originates from a user allocation or `backend/app/mcda.py`.

**Why an LLM beats a rules engine here:** a rules engine cannot enumerate the
decision space — *what matters* differs per person. The LLM extracts the real
decision, challenges the framing, constructs alternatives the user never named,
and reads affect in prose (detecting they keep circling back to one route). The
split is principled: LLMs are systematically overconfident, so we never trust them
for numbers — those stay transparent, reproducible, and auditable.

---

## 3. Human in the Loop — the one decision the AI does not make

**The AI never assigns the user's values.** The LLM *proposes* criteria, but the
human distributes 100 points across criteria (the weights) and 100 points across
routes per criterion (the scores). The ranking is computed **entirely** from
numbers the user committed — "best given the weights *you* set." Values aren't
inferable from population data, so the model is structurally barred from setting
them. The LLM proposes; the human decides and ratifies (including correcting the
inferred gut-pull).

---

## 4. Responsible AI Guardrail — one real risk + one real mitigation

**Risk:** false confidence / over-reliance — the user treats the top-scored route
as a verdict and stops thinking.

**Mitigation:** the winner is never shown as an answer. It's framed *"best given
the weights you set,"* displayed beside the runner-up's closeness and the exact
flip threshold ("moving ~2 points flips it"), plus an advisory pre-mortem.
Uncertainty is the centerpiece, not a footnote.

**Bonus guardrail (distress safety):** a deterministic keyword safety-net runs
every turn (offline) alongside a light-model tone classifier. A genuine distress
signal *latches* the session into a gentle Crisis pipeline mid-flow and
**suppresses all scoring** — a person in crisis is never dropped into "allocate
100 points."

---

## 5. Decision Impact — what changes for the user

**Before:** the user loops anxiously and either freezes or defers to the most
confident-sounding voice.

**After:** they leave with a decision *they authored and can audit* — they know
which single assumption it rests on, how close the runner-up is, what would flip
it, and one concrete next step to test that assumption this week. Nothing was
decided *for* them; their own reasoning was made legible. No "correct answer" is
ever shown.

---

## 6. How we built it (Tech stack)

| Layer | Choice |
|-------|--------|
| Frontend | Next.js (App Router) + Tailwind — live token streaming, per-route theming, the reckoning choreography |
| Streaming | Server-Sent Events (SSE) for live `<think>` tokens + stage chips |
| Backend | FastAPI (Python) — holds the deterministic MCDA layer; proxies the model |
| LLM runtime | Local `qwen3:8b` via Ollama (emits real `<think>` blocks); cloud free-tier in pro mode |
| Persistence | SQLite decision journal |
| Math | Pure Python module + pytest (closed-form sensitivity, brute-force cross-checked) |

---

## 7. AI tools & data sources — full disclosure

**AI models / tools used:**
- **Reasoning model:** `qwen3:8b` (local, via Ollama). In pro/cloud mode, hosted
  free-tier models with rotation + fallback: **Groq, Google Gemini, Cerebras,
  OpenRouter, Mistral, Together, OpenAI** (chain: cloud → local Ollama → offline mock).
- **Light model** (`qwen3:1.7b`): router / tone-classification / summary compression.
- **Web search (Small pipeline only):** **Tavily** API — results shown as
  facts-with-provenance, **never scored**.

**Data sources:**
- The **user's own free-text input and point allocations** — nothing else.
- A **local SQLite journal** (on-device). We collect no external/personal datasets.
- **The model does not learn** from sessions; the journal honestly does not claim it does.

---

## 8. Demo video — 3–5 minute shot list

> Aim for 3–5 min. The core insight beat is ~90s; pad to length by also showing
> the **router** and the **breadth** of pipelines so it's not just one flow.

1. **(0:00–0:30) Hook + the problem.** One line on the anxious-loop problem and
   "an answer you can't audit."
2. **(0:30–1:00) Router + confirm.** Type a messy career decision; show the router
   classifying it and **you confirming the pipeline** before anything commits.
3. **(1:00–2:00) It thinks, visibly.** Hero hop streams `<think>` live; stage chips
   light up; it extracts the real decision and a route you didn't name (defer a year).
   Then it surfaces a **hidden factor** ("you didn't mention social comparison /
   FOMO — include it?"). Click yes.
4. **(2:00–3:00) The Reckoning.** Allocate scores, set weights — college leads. Drag
   weight from *security* toward *growth* → the leader **flips live**. Show the hinge
   ("rests on security mattering more than growth — ~2 points flips it") + pre-mortem
   + the one concrete next step saved to the journal.
5. **(3:00–4:00) Breadth.** Quickly show the **Small** pipeline (3 questions + live
   web facts, no scoring) and the **Crisis** path (gentle, no scoring) to prove the
   stakes-sized routing.
6. **(4:00–4:30) Close.** "No correct answer was ever shown — the decision is yours,
   and you can audit every number."

---

## 9. Pre-submission checklist

- [x] **Project description** — problem + user (§1)
- [x] **AI Architecture** — inputs and outputs (§2)
- [x] **Human in the Loop** — one specific decision the AI doesn't make (§3)
- [x] **Responsible AI Guardrail** — one real risk + one real mitigation (§4)
- [x] **Decision Impact** — what changes for the user (§5)
- [ ] **Demo video 3–5 min** showing the tool working — *record using §8 shot list*
- [x] **AI tools & data sources disclosed** (§7)
- [ ] **Team members added in Devpost** — *confirm each invite is accepted*
