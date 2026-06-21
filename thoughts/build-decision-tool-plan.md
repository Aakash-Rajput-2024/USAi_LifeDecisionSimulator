# Goal
Turn the description below into a concrete **action plan** I can execute: an ordered, time-boxed list of steps that takes this from idea to a working, demo-able build. The product is an AI decision-support tool that helps a user *structure their own reasoning and values* about a high-stakes life decision — it deliberately does NOT predict outcomes or tell them the "right" answer.

# The project

## What it does
- Helps the user **discover what they actually value and the one unknown they must resolve before deciding.** It never surfaces a single recommended option. There is no "correct answer" — only "best given the weights you set."
- **Flow:** messy free-text input (e.g. "should I take a drop, go to a compromised college, or do a partial drop?") → the LLM converts it into distinct routes C1/C2/C3 (C1 = drop, C2 = college, C3 = partial drop) → the tool explores each route **unbiased**, one at a time, asking the user reflective questions per route, e.g.:
  - "Why did you think of taking this route?"
  - "How would you feel while your friend is in college?"
  - "Why are you NOT considering this route?"
  → the user sets weights on what matters → deterministic scoring → output is "your dominant factor + your key untested assumption" → one concrete next step → a decision journal entry.
- **UI:** the background/theme can shift per route being explored (drop vs. college vs. partial drop) to make each scenario feel distinct.

## The framework spine
UMass Dartmouth "7 Steps to Effective Decision Making," used so the tool never collapses into "the tool gives the answer":
- **Steps 1–3 (identify decision / gather info / identify alternatives) = the LLM's job.** It doesn't just accept "grad school feels safe but the startup is exciting" — it extracts the real decision, challenges the framing when warranted ("the question underneath is whether you want to do research at all"), splits gathering into internal (self-assessment) vs. external (labor-market / cost-of-living data), and constructs alternatives the user didn't see (defer a year, part-time + courses).
- **Step 4 (weigh the evidence) = the hinge.** Deterministic math lives here (weighted MCDA scoring + sensitivity analysis), NOT the LLM. "Imagine carrying each option to the end" = the pre-mortem (failure modes, not confident prediction). "Priority order based on your own value system" = the human-in-the-loop lock: the AI never assigns the weights, the user does.
- **Steps 5–7 = refuse to give an answer.** Step 5/6: present the top-scored option as a *decision input*, not a verdict ("given your weights, A leads but it's a hair from C, and the whole thing hinges on one assumption — that the startup pays enough to live on") → step 6 payoff is one concrete next step ("go verify that this week," an implementation intention). Step 7: a lightweight **decision journal** records what they decided, the weights they set, and the assumption they flagged, then prompts them to revisit — combats hindsight bias and gives an honest "review & improve" loop without faking that the model learns.

## Architecture
- **Hybrid.** LLM = open-ended reasoning a rules engine structurally can't do (you can't pre-enumerate every decision type and every relevant factor; what matters differs per person). Deterministic layer = all the math (weighted scoring, sensitivity, comparisons) so numbers are transparent and reproducible, never hallucinated.
- The LLM is **deliberately never trusted to produce numbers or confidence levels**, because the calibration research shows it can't. That split is also the responsible-AI story.
- **Local Testing (Ollama):** The application runs entirely on `localhost` utilizing a local Ollama model instance (e.g. `llama3.1:latest`) for reasoning, parsing, and analysis, making testing and iterative feedback self-contained.
- **Thinking Process Visualization:** The web application UI must display the LLM's thinking process (the raw reasoning blocks/thought steps) live as it streams, allowing the user to judge and audit the AI's internal reasoning.
- **Single-Path Focus:** The UI must enforce a "live the path one at a time" experience, presenting questions, pre-mortems, and rating inputs for one alternative route at a time rather than overwhelming the user with all choices at once.

## Six signature features
1. **Hidden-factor surfacing** — "You didn't mention X; for someone in your situation X often outweighs what you listed — include it?"
2. **"What flips your decision"** — compute which single input, if changed, reverses the leading option (sensitivity analysis).
3. **AI pre-mortem** — "It's two years later and this went badly — what's the most likely reason?", run per option (Klein; prospective hindsight ~30% better at surfacing risk).
4. **Values-weighting view** — show how the leader changes under different priorities ("weight security → A; weight growth → C").
5. **Intuition-vs-stated-weights gap** — when the stated-weights winner (A) diverges from the gut pull (they keep circling back to C), surface the gap: "your intuition may encode a priority you haven't named — what is it about C?"
6. **Decision journal** — step 7 above.

## Supporting research (cite where it strengthens the work)
Kahneman/Tversky prospect theory + System 1/System 2 (biases that wreck big decisions live in System 1; the tool forces System-2 engagement); MCDA / weighted-sum (Franklin 1772 — ranking depends entirely on chosen weights, the philosophical heart of the tool); Klein pre-mortem + Mitchell/Russo/Pennington 1989 (~30% effect); LLM overconfidence/calibration literature (systematic overconfidence, reasoning models sometimes worse; high-confidence wrong answers); unstructured-elicitation finding (fine-tuned LLMs capture >25% more info from free text — validates the messy-input front end); trust-vs-uncertainty tension (certainty cues raise user trust, uncertainty cues lower it below baseline — so honest design *costs* trust, and we choose it anyway because building blind trust in an uncertain life decision is the actual harm).

# How it's judged
The work is scored against these criteria — weight the plan toward them:
- **AI Reasoning (highest weight, ~30%)** — must give a concrete answer to "why is an LLM better here than a rules engine?", tied to specific features, not hand-waved. The hybrid split is the core of this answer.
- **Solution Design (~25%)** — a clean input → reasoning → output → action pipeline with a clear user decision moment.
- **Responsible AI / human-in-the-loop (required)** — state the risk (false confidence / over-reliance; LLM priors skewing toward conventional "safe" choices), the mitigation (uncertainty as the visual centerpiece; never a single recommended option; pre-mortem and "what flips it" as guardrails), and the human-in-the-loop lock (the AI never assigns the user's values — values aren't inferable from population data).
- **Avoid the penalized failure modes** — presenting outputs as definitive/correct answers; false confidence in uncertain outcomes; vague "machine learning analyzes patterns" claims without saying what it learns.

# What I want back: the action plan
A single document with:
1. **Architecture + mapping** — the LLM layer, deterministic layer, and human-in-the-loop lock, with each of the 7 steps and all 6 signature features placed on it. Include the actual elicitation prompt flow for steps 1–3 and the scoring/sensitivity formula for step 4.
2. **Tech stack** — recommended stack sized to ~4 days, one-line justification each. No-code/low-code is acceptable.
3. **Day-by-day action plan** — sequenced by dependency, each item with a rough time-box and an owner placeholder. Call out the single riskiest piece and what to build first to de-risk it. Mark the **MVP cut line**: the minimum that still lands the "confusion → clarity → action" moment, vs. stretch.
4. **~90-second demo script** — the one on-screen insight moment (messy anxious input → tool extracts real priorities → ranking flips with the weighting → flags the one untested assumption → sends them to verify it).
5. **Draft answers** (bullet-level) for "AI Architecture Explanation" and "Responsible AI / human-in-the-loop," with citations slotted in.
6. **Risk / guardrail list** — the top ways this build drifts into the "tool gives the answer" failure mode, and the guardrail for each.

# How to work
- Lead with the architecture + mapping so I can sanity-check the spine before the schedule.
- Pick sensible defaults for anything unstated (assume a small coding team, ~4 days, the drop/college/partial-drop flagship decision) — note the assumption and proceed; don't stall on questions.
- Build ON this description. Do NOT re-explain it back to me or re-derive the research.

# Success criteria
- A teammate could start building Day 1 from this without asking what to do next.
- Every one of the 6 signature features has a home in the architecture and a day it's built (or is explicitly stretch).
- The "why an LLM beats a rules engine" argument is concrete and tied to specific features.
- Nothing in the plan presents an option as the "correct answer."

Work token-efficiently:
- Be direct. Skip preamble, filler, and restating the request back to me.
- Don't re-quote the large context above — reference it.
- Read narrowly and on demand: target what you need, not everything.
- Prefer the smallest output that fully satisfies the goal.
- Don't repeat work; reuse earlier results instead of regenerating them.
- Match response length to the task — expand only where it genuinely adds value.
