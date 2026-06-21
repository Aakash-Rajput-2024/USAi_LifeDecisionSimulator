# Implementation Plan — AI Decision-Support Tool ("Live the Path")

> A decision-support tool that helps a user **structure their own reasoning and values** about a high-stakes life decision. It never predicts outcomes and never surfaces a single "correct" answer — only *"best given the weights you set."* The hybrid split (LLM for open-ended reasoning, deterministic layer for all math) is the core of the product and the core of its responsible-AI story.

This document is executable: a teammate can start Day 1 from it without asking what to do next. Every decision below was deliberately resolved — see the **Decisions Ledger** for the rationale on each.

---

## 0. Decisions Ledger (locked)

Every contested design choice, resolved. This is the contract the rest of the plan is built on.

| # | Decision | Resolution | Why |
|---|----------|------------|-----|
| D1 | Who produces the performance-matrix cells | **User**, never the LLM | Airtight "we never trust the LLM for numbers" story; zero LLM-authored numbers anywhere in the score |
| D2 | Scoring mechanic | **Per-criterion constant-sum**: 100 points distributed across routes, per criterion | Natively normalized (no separate normalization to explain/break), forces trade-offs, preserves intensity for sensitivity |
| D3 | Where criteria come from | **LLM proposes → user approves/edits**, cap **4–6** | The human-in-the-loop lock applied to *structure*, not just weights; home for feature #1 |
| D4 | When criteria are distilled | **After** per-route reflective questions | Reflective answers are the raw material; distilling after is what makes #1 land |
| D5 | Flow shape | **Solo per-route exploration → comparative "reckoning" screen** | Resolves the constant-sum-is-cross-route vs single-path-UX tension; the shift *is* the System-1→System-2 transition |
| D6 | Weight mechanic | **Constant-sum on criteria** (100 points across criteria) | Same mental model as scoring, natively normalized, forces "security > status" trade-offs |
| D7 | Gut-pull capture (feature #5 input) | **LLM-inferred → user-confirmed** ("it sounded like you leaned toward C — right?") | Keeps the LLM-only win (affect detection in free text) *and* the HITL lock (user ratifies their own gut); silent inference would fabricate gaps = penalized failure mode |
| D8 | Sensitivity (feature #2) | **Weights-only, pairwise minimum-transfer**; flip = argmax change | Cheap closed-form, respects constant-sum exactly, produces one clean demo sentence |
| D9 | "Key untested assumption" source | **Bound to the sensitivity result**, LLM only *phrases* it | Grounds the assumption in the deterministic layer; unifies #2 and the final output into one computation surfaced twice |
| D10 | Pre-mortem (feature #3) effect on math | **Advisory only** — never touches numbers | Preserves reproducibility; avoids infinite revise-rescore loop |
| D11 | Pre-mortem scope in MVP | **Winning-route only**, as a demo beat | One cheap hop, big rubric value, emotionally sticky; ×3 is stretch |
| D12 | Model | **Reasoning model** (`qwen3:8b` or `deepseek-r1:8b`), **not** `llama3.1` | `llama3.1` emits no `<think>` blocks; spec mandates streaming raw reasoning |
| D13 | Visible thinking-block streaming | **One hero hop only** (input → routes + criteria + hidden-factor) | Controls latency across ~7 hops while keeping the "it's thinking" beat |
| D14 | Stack | **Next.js (UI) + FastAPI (math + Ollama proxy) + SQLite (journal)** | Streamlit/Gradio fight the two signature requirements (live token streaming, per-route theming + reckoning choreography) |

---

## 1. Architecture + Mapping

### 1.1 The three layers

```
┌─────────────────────────────────────────────────────────────────┐
│ LLM LAYER (qwen3:8b / deepseek-r1:8b, local via Ollama)           │
│ Open-ended reasoning a rules engine structurally cannot do.       │
│ NEVER produces numbers, scores, weights, or confidence levels.    │
│  • Extract real decision + challenge framing      (Step 1)        │
│  • Construct routes C1/C2/C3 the user named + ones they didn't (Step 3) │
│  • Run per-route reflective elicitation           (Step 2 internal)│
│  • Distill 4–6 criteria from the transcript                       │
│  • Surface hidden factors (#1)                                    │
│  • Infer gut-pull as a *hypothesis* (#5)                          │
│  • Generate pre-mortem failure modes (#3, advisory)               │
│  • PHRASE the deterministic assumption in human language          │
└───────────────────────────────┬───────────────────────────────────┘
                                 │  structured JSON only
                                 ▼
┌─────────────────────────────────────────────────────────────────┐
│ HUMAN-IN-THE-LOOP LOCK (the user, on the Reckoning screen)        │
│ The AI never assigns values — values aren't inferable from        │
│ population data. The human commits every number.                  │
│  • Approves / edits / renames the criteria list                   │
│  • Distributes 100 pts across routes per criterion (the scores)   │
│  • Distributes 100 pts across criteria (the weights)              │
│  • Confirms or corrects the inferred gut-pull                     │
└───────────────────────────────┬───────────────────────────────────┘
                                 │  numbers
                                 ▼
┌─────────────────────────────────────────────────────────────────┐
│ DETERMINISTIC LAYER (pure Python in FastAPI, unit-tested)         │
│ All math. Transparent, reproducible, never hallucinated.          │
│  • Weighted-sum MCDA score per route          (Step 4)            │
│  • Winner = argmax; dominant factor = largest contribution        │
│  • Sensitivity: pairwise min-transfer "what flips it" (#2)        │
│  • Values-weighting live re-render (#4)                           │
│  • Intuition-vs-stated gap = compare(gut, winner) (#5)            │
│  • Journal write (#6)                          (Step 7)           │
└─────────────────────────────────────────────────────────────────┘
```

### 1.2 The 7 steps → layer mapping (UMass Dartmouth spine)

| Step | Owner | What happens |
|------|-------|--------------|
| 1. Identify the decision | **LLM** | Extracts the *real* decision from messy free text; challenges the framing when warranted ("the question underneath is whether you want research at all") |
| 2. Gather information | **LLM (internal) + user** | Splits into internal (per-route reflective questions) vs external (labelled, deferred to stretch grounding) |
| 3. Identify alternatives | **LLM** | Builds routes C1/C2/C3, *including ones the user didn't name* (defer a year, part-time + courses) |
| 4. Weigh the evidence | **Deterministic + HITL** | The hinge. User sets scores + weights; math computes winner, dominant factor, sensitivity. Pre-mortem = prospective hindsight, advisory |
| 5. Choose among alternatives | **Deterministic, presented as input** | Top-scored route shown as a *decision input*, not a verdict |
| 6. Take action | **System** | One concrete next step = implementation intention ("verify the one assumption this week") |
| 7. Review & improve | **Deterministic (journal)** | Records decision, weights, flagged assumption; prompts a revisit. Honest "review" loop without faking that the model learns |

### 1.3 The 6 signature features → home + build day

| # | Feature | Lives in | MVP? | Day |
|---|---------|----------|------|-----|
| 1 | Hidden-factor surfacing | LLM (criteria-distillation hop) | **MVP** | Day 2 |
| 2 | "What flips your decision" (sensitivity) | Deterministic | **MVP** | Day 1 (math) / Day 3 (UI) |
| 3 | AI pre-mortem | LLM (advisory) | **MVP — winning route only** | Day 4 AM |
| 4 | Values-weighting view | Deterministic (live re-render) | **MVP** | Day 3 |
| 5 | Intuition-vs-stated-weights gap | LLM-infer → user-confirm + deterministic compare | **MVP** | Day 3 |
| 6 | Decision journal | Deterministic + SQLite | **MVP (write)** / revisit-loop stretch | Day 3 (write) |

### 1.4 Elicitation prompt flow (Steps 1–3)

All LLM calls demand **strict JSON** (validated, retried on parse failure). Temperatures low (0.2–0.4) for extraction hops.

**Hop A — Decision + routes (the HERO hop, thinking streamed live):**
```
SYSTEM: You structure decisions; you never recommend one. Read the user's
free text. Extract the core decision. If the surface question hides a deeper
one, name it. List the routes the user mentioned AND up to 2 they did NOT see
(e.g. defer a year, part-time + courses). Do not evaluate or rank.
OUTPUT JSON: {
  "decision": str,
  "deeper_question": str | null,
  "routes": [{"id":"C1","label":str,"description":str,"user_named":bool}, ...]
}
USER: <messy free text>
```

**Hop B — Per-route reflective elicitation (Step 2 internal), one route at a time:**
For each route, ask (UI shows one route, themed):
- "Why did you think of taking this route?"
- "How would you feel while [salient contrast, e.g. 'your friend is in college']?"
- "Why are you NOT considering this route?" *(only if user_named=false, reframed: "What made you skip this one?")*

**Hop C — Criteria distillation + hidden-factor (#1), after all routes explored:**
```
SYSTEM: From the transcript, distill 4–6 distinct, near-MECE criteria this
person actually cares about. Then name ONE factor they did NOT mention that
often outweighs what they listed for someone in their situation. Do not weight
or score anything.
OUTPUT JSON: {
  "criteria": [{"id":str,"name":str,"evidence":str}, ...],   // 4–6
  "hidden_factor": {"name":str,"why":str} | null
}
```
→ UI presents criteria for **user approval/edit** + the hidden-factor as a *question* ("include it?").

**Hop D — Gut-pull hypothesis (#5 input):**
```
SYSTEM: From the transcript, guess which route the user is emotionally leaning
toward and why (word count, affect, repetition). This is a HYPOTHESIS, not a
fact. OUTPUT JSON: {"gut_route":str,"reason":str}
```
→ UI surfaces as a confirm/correct question. Confirmed answer feeds #5.

**Hop E (Day 4) — Pre-mortem, winning route only (#3, advisory):**
```
SYSTEM: It is two years later and the user chose <winning route>. It went
badly. Give the 2–3 most likely reasons. These are failure modes to consider,
not predictions. OUTPUT JSON: {"failure_modes":[{"reason":str,"early_sign":str}]}
```

**Hop F — Assumption phrasing (#9, grounded in the math):**
The deterministic layer computes *which* weight-pair the result hinges on; the LLM only translates:
```
SYSTEM: The math shows the result flips if the user moves <δ> points from
<criterion_i> to <criterion_j>. Phrase, in one sentence, the assumption this
decision rests on. Do NOT add new claims. OUTPUT JSON: {"assumption":str}
```

### 1.5 Step 4 — the formulas (deterministic layer)

**Notation**
- Routes `R = {C1, C2, C3}`, n routes.
- Criteria `K = {k₁…k_m}`, 4 ≤ m ≤ 6.
- **Scores** (user, constant-sum per criterion): for each criterion `k`, user allocates 100 points across routes → `s[r,k]`, with `Σ_r s[r,k] = 100`. Normalize: `ŝ[r,k] = s[r,k] / 100 ∈ [0,1]`.
- **Weights** (user, constant-sum across criteria): `w[k]`, `Σ_k w[k] = 100`. Normalize: `ŵ[k] = w[k] / 100`.

**Score per route**
```
V(r) = Σ_k  ŵ[k] · ŝ[r,k]
```
**Winner** `r* = argmax_r V(r)`.
**Dominant factor** of the winner: `k_dom = argmax_k ( ŵ[k] · ŝ[r*,k] )` — the criterion contributing most to the winner's score (deterministic; this is the "your dominant factor" output).

**Sensitivity — "what flips your decision" (#2), weights-only pairwise transfer.**
Transfer `δ` points from criterion `kᵢ` to `kⱼ` (0 ≤ δ ≤ w[kᵢ]). Because `V` is linear in weights:
```
V_δ(r) = V(r) + (δ/100) · ( ŝ[r,kⱼ] − ŝ[r,kᵢ] )
```
A challenger `r'` overtakes `r*` when `V_δ(r') ≥ V_δ(r*)`. Solving:
```
Let A = ( ŝ[r',kⱼ] − ŝ[r',kᵢ] ) − ( ŝ[r*,kⱼ] − ŝ[r*,kᵢ] )
Let B = V(r*) − V(r')                         // ≥ 0
δ*(kᵢ→kⱼ, r') = 100 · B / A    if A > 0 and (100·B/A) ≤ w[kᵢ]
              = ∞ (infeasible)  otherwise
```
**The flip** = `min` of `δ*` over all ordered criterion pairs `(kᵢ,kⱼ)` and challengers `r'`. Output: *"Moving δ\* points from kᵢ to kⱼ flips r\*→r'."* Cost is `O(m² · n)` — trivial. The pair with the minimum `δ*` **is** the key untested assumption (Hop F phrases it).

**Values-weighting view (#4):** the Reckoning screen recomputes `V(r)` on every weight change and re-renders the ranking live (presets: "weight security" / "weight growth" snap the weights and show the leader change).

**Intuition gap (#5):** `gap = (confirmed_gut_route ≠ r*)`. If true, surface: *"Your stated weights point to r\*, but your gut leaned toward [gut] — what does [gut] encode that you haven't named?"*

---

## 2. Tech Stack (sized to 4 days)

| Layer | Choice | One-line justification |
|-------|--------|------------------------|
| Frontend | **Next.js (App Router) + Tailwind** | Owns live token streaming, per-route theming, and the single-path→reckoning choreography — the signature UX Streamlit/Gradio fight |
| Streaming | **Server-Sent Events (SSE)** | Simplest one-way stream of `<think>` tokens + structured pipeline-stage events to the UI |
| Backend | **FastAPI (Python)** | Holds the deterministic MCDA layer in the cleanest numeric language; proxies Ollama; one async service |
| LLM runtime | **Ollama, `qwen3:8b`** (fallback `deepseek-r1:8b`) | Local, self-contained, emits real `<think>` blocks; 8B fits an M3 Pro and stays interactive |
| Persistence | **SQLite** | Zero-config decision journal; a single file, trivially demoable |
| Math | **Pure Python module + pytest** | Scoring/sensitivity as pure functions = fully testable with no LLM in the loop |

---

## 3. Day-by-Day Action Plan

**Owners:** `[AI]` prompts/LLM, `[BE]` backend/math, `[FE]` frontend, `[ALL]`.
**The single riskiest piece: getting the local reasoning model to return reliable structured JSON for route/criteria extraction (Hops A & C).** Everything downstream depends on it, and small local models drift from schema. **De-risk it first (Day 1 AM)** with schema validation + a retry/repair loop, before any UI exists.

### Day 0 — Setup (½ day, can overlap Day 1 AM) · `[ALL]`
- [ ] Pull `qwen3:8b` via Ollama; confirm `<think>` streaming over HTTP.
- [ ] Next.js + FastAPI skeleton; SSE "hello-world" streaming tokens browser ← server.
- [ ] SQLite schema: `journal(id, created_at, decision, criteria_json, weights_json, scores_json, winner, assumption, gut_route, revisit_at)`.

### Day 1 — De-risk the two ends of the pipeline (build inward) ⚠️
- [ ] **`[AI/BE]` Hop A: free-text → `{decision, deeper_question, routes[]}`** with JSON-schema validation + retry-on-parse-fail. **This is the riskiest piece — prove it Day 1.** *(3h)*
- [ ] **`[BE]` Deterministic MCDA module**: `score()`, `winner()`, `dominant_factor()`, `sensitivity()` (closed-form pairwise transfer) as pure functions + **pytest** with hand-checked fixtures. No LLM — fully testable in isolation. *(4h)*
- [ ] `[BE]` Wire Ollama proxy + SSE event protocol (`{type: "think"|"stage"|"json", ...}`). *(1h)*

### Day 2 — LLM reasoning hops + core flow shell
- [ ] `[AI/BE]` Hop C (criteria distillation + hidden-factor #1) and Hop D (gut-pull inference). *(3h)*
- [ ] `[FE]` Input screen → per-route exploration screens (solo, **themed background per route**), reflective questions (Hop B). *(3h)*
- [ ] `[FE/BE]` **Hero-hop thinking stream** rendered live in the UI (Hop A's `<think>` + structured stage chips). *(2h)*

### Day 3 — The Reckoning screen (where the product lands)
- [ ] `[FE]` Constant-sum **scoring widget** (100-pt allocator across routes, per criterion) + **weighting widget** (100-pt across criteria). *(3h)*
- [ ] `[FE/BE]` Live re-render of ranking on weight change — **values-weighting view (#4)** + presets. *(1.5h)*
- [ ] `[FE/BE]` **"What flips it" (#2)** display from `sensitivity()`; winner + dominant factor. *(1.5h)*
- [ ] `[FE]` **Gut-confirm UI (#5)** + gap surfacing. *(1h)*
- [ ] `[BE]` Hop F (assumption phrasing) wired to the sensitivity result; **journal write (#6)**. *(1h)*

### Day 4 — Demo beat, polish, stretch
- [ ] `[AI/BE]` **Hop E: winning-route pre-mortem (#3)** + UI beat ("here's how this most likely goes wrong"). *(2h)*
- [ ] `[ALL]` Theme polish, the one concrete next step (Step 6), end-to-end rehearsal, latency tuning (collapse non-hero hops). *(3h)*
- [ ] **Stretch, in priority order:** ×3 all-routes pre-mortem → journal revisit-loop (stub: "we'll prompt you in 30 days") → score-perturbation sensitivity → external/factual grounded scoring (salary/cost-of-living for objective criteria).

### MVP cut line
**IN (lands confusion → clarity → action):** core spine (input → routes → criteria → score → weight → winner) + **#1, #2, #4, #5**, winning-route **#3**, and journal **write**.
**OUT (stretch):** ×3 pre-mortem, journal revisit-loop, score-perturbation sensitivity, external data grounding.

---

## 4. ~90-Second Demo Script

> One on-screen insight moment: messy anxious input → tool extracts real priorities → ranking flips with the weighting → flags the one untested assumption → sends them to verify it.

1. **(0–15s) Messy input.** Type: *"idk should I take a drop, go to this compromised college, or do a partial drop — everyone's moving on and I feel stuck."* Hit go.
2. **(15–35s) It thinks, visibly.** The hero hop streams its `<think>` blocks live; stage chips light up: *extracting decision → found routes C1 (drop) / C2 (college) / C3 (partial) → +1 route you didn't name: defer a year.*
3. **(35–55s) It surfaces a hidden factor.** After quick per-route reflection, criteria appear — and: *"You didn't mention **social comparison / FOMO**; for someone in your situation that often outweighs what you listed — include it?"* Click yes.
4. **(55–70s) The Reckoning.** All three routes converge. Allocate scores, set weights. Leader = **C2 (college)**. Nudge weight from *security* toward *growth* → **ranking flips to C1 (drop)** live.
5. **(70–82s) The hinge + pre-mortem.** *"Your result hinges on security genuinely mattering more than growth — moving 12 points flips it."* And: *"Two years out, if the drop went badly, the likeliest reason is burnout with no structure."*
6. **(82–90s) Action.** *"This week, verify the one thing it all rests on: talk to two people who took a drop and ask how they kept structure."* Saved to the decision journal. **No 'correct answer' was ever shown.**

---

## 5. Draft Rubric Answers

### 5.1 AI Architecture Explanation — "why is an LLM better here than a rules engine?"
- **A rules engine cannot enumerate the decision space.** You can't pre-list every life-decision type or every factor that matters — *what* matters differs per person. The LLM extracts the real decision, challenges the framing, and constructs alternatives the user never named (#1, #3) — open-ended reasoning a fixed ruleset structurally can't do. (Unstructured-elicitation finding: fine-tuned LLMs capture >25% more info from free text — validates the messy-input front end.)
- **It reads affect and language, not just fields.** Detecting that a user *keeps circling back to C* (#5) is a genuinely LLM-only move; a rules engine has no access to lean encoded in prose.
- **The split is deliberate and principled.** The LLM does language; the deterministic layer does every number. We never trust the LLM for scores, weights, or confidence — the calibration literature shows LLMs are systematically overconfident, and *reasoning models are sometimes worse* (high-confidence wrong answers). So numbers are transparent, reproducible, and never hallucinated — and the user can audit the model's raw reasoning as it streams.

### 5.2 Responsible AI / Human-in-the-Loop
- **The risk:** false confidence / over-reliance, and LLM priors skewing toward conventional "safe" choices. (Trust-vs-uncertainty tension: certainty cues raise trust, uncertainty cues lower it below baseline — so honest design *costs* trust. We choose it anyway, because building blind trust in an uncertain life decision is the actual harm.)
- **The mitigation:** uncertainty is the visual centerpiece, never a single recommended option; the pre-mortem (Klein; Mitchell/Russo/Pennington 1989, ~30% better at surfacing risk) and "what flips it" act as guardrails against premature certainty.
- **The human-in-the-loop lock:** the AI never assigns the user's values — values aren't inferable from population data. The user commits every number (scores, weights), approves the criteria, and ratifies their own gut. The LLM proposes; the human decides. (MCDA / weighted-sum, Franklin 1772: the ranking depends entirely on chosen weights — the philosophical heart of the tool.)
- **System 1 → System 2:** biases that wreck big decisions live in System 1 (Kahneman/Tversky); the solo-exploration → comparative-reckoning flow forces deliberate System-2 engagement.

---

## 6. Risk / Guardrail List

| # | Drift toward "the tool gives the answer" | Guardrail |
|---|------------------------------------------|-----------|
| R1 | Presenting the top-scored route as a verdict | Always framed as *"best **given the weights you set**"*; show the runner-up's closeness and the flip threshold beside it |
| R2 | LLM authoring any number | Hard architectural rule: LLM returns only text/JSON labels; every number originates from a user allocation or the deterministic layer. No LLM number ever reaches the score |
| R3 | Silent gut-pull inference fabricating a "gap" | #5 inference is a *hypothesis the user confirms* (D7); the unconfirmed guess never feeds the math |
| R4 | "Thinking theater" — faking reasoning on a non-reasoning model | Use a real reasoning model (D12); stream genuine `<think>` blocks, never prompt-faked ones |
| R5 | Pre-mortem read as a prediction | Framed as prospective hindsight ("*if* it went badly, the likely reason"), advisory-only, never altering the score (D10) |
| R6 | Hidden-factor / criteria imposed on the user | Every LLM-proposed criterion and factor is an editable, approvable question — never auto-applied (D3) |
| R7 | Vague "the AI analyzes patterns" claims | We state exactly what each layer does and does not do (§1, §5.1); the journal honestly does *not* claim the model learns |
| R8 | Latency making the demo feel like a black box | Visible thinking on the hero hop only (D13); stage chips keep the rest legible; collapse cheap hops |

---

## 7. Open / Deferred (not blocking Day 1)
- External/factual scoring grounding (salary, cost-of-living) for objective criteria — stretch branch from D1.
- Journal revisit-loop scheduling (email/notification) — stub for MVP.
- Score-perturbation sensitivity (in addition to weights-only) — stretch from D8.
