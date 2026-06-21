# Forged prompt — rework "Live the Path" into routed decision pipelines

Saved by /prompt-forge. Mode: iterate-and-improve. Paste the block below into Claude (in this repo).

```
# What exists now
"Live the Path" — a personal-decision tool in this repo. Read these before proposing anything:
- backend/app/main.py — FastAPI seam. One LLM provider resolved at startup; endpoints
  /api/decision/start (SSE hero hop), /api/criteria, /api/gut, /api/premortem,
  /api/assumption, /api/score (pure MCDA, no LLM), /api/journal.
- backend/app/llm.py — `LLMProvider` base interface with stream_hero / criteria / gut /
  premortem / assumption; two impls (`OllamaProvider` = local qwen3:8b with streamed
  <think> + Ollama structured-output JSON + Pydantic validate/repair; `MockProvider` =
  deterministic offline fallback). `resolve_provider()` auto-picks Ollama if the model is
  pulled, else Mock.
- backend/app/prompts.py — every system prompt + flat JSON schema today, named HOP_A..HOP_F.
- backend/app/schemas.py — Pydantic contracts the LLM must return (text/labels only).
- backend/app/mcda.py — deterministic weighted-sum scoring, winner, dominant factor,
  sensitivity ("what flips it"). NEVER calls the LLM.
- frontend/ — Next.js phase flow: input → thinking → explore → criteria → reckoning →
  premortem → action. In ReckoningScreen.tsx, sliders were already replaced by `WeightDuel`,
  a pairwise "which matters more?" elicitation with a rolling tally. Do not redo that.

The whole flow today is one-size-fits-all. I want it to route each decision into a pipeline
sized to the stakes, carry memory across questions, and end with a real decision aid.

# Improvement goal
Add the following capabilities, reusing the existing provider/prompt/schema/MCDA patterns. Treat
each numbered item as a requirement:

1. **Query router (first hop on every query).** Classify the user's opening text into one of four
   pipelines and route accordingly:
   - **Small** — low long-run impact, daily-life (breakfast, which product). Hard cap of **3
     questions** per choice. Give this pipeline a **web-search / tool-call** ability so it can pull
     exact facts (price, nutrition, specs). Probe *why* the user is leaning each way.
   - **Medium** — affects months not years, no large money/time loss (which of my projects, which
     party invite — emotional side matters).
   - **Career / Future** — large money/time, affects years or a life (two career paths, quit job
     to start a business).
   - **Life Crisis** — user feels life-or-death stakes. Maximum sensitivity, no harsh statements.
   Pick a sensible, escalating question budget for Medium/Career and state it.

2. **Mid-conversation escalation flag.** Any pipeline can be flipped into **Life Crisis** mid-flow
   if signals (including the tone bot, item 7) suggest stakes have elevated. Once flipped, switch
   to the sensitive mode for the rest of the session.

3. **Rolling memory.** Keep a running summary of everything the user has said; condition every new
   question on it. When the summary grows past a threshold, compress it down. Persist it across hops.

4. **Adaptive, sequential questioning.** Generate each next question only *after* the previous
   answer, building on it and on the rolling summary — so the user feels heard. Do not ask priorities
   via sliders; ask questions (the `WeightDuel` pattern is the precedent — extend that principle).

5. **Two transcripts.** Maintain two copies of the conversation: one fed into the rolling-summary
   loop (item 3), and one kept raw/intact for end-of-session tone analysis (item 7).

6. **End-of-session decision aid.** When questioning ends, summarize the **pros and cons of every
   option** the user weighed, show it, and ask: "does this help you make up your mind?"

7. **Separate tone-analysis bot.** A distinct LLM role (its own provider method + prompt + schema)
   that reads the raw transcript (item 5) — at session end for a tone read, and live enough to feed
   the escalation flag (item 2).

8. **Consolidate all prompts into prompts.py.** Every system prompt for every pipeline, the router,
   and the tone bot lives in prompts.py, clearly named by role/pipeline (keep the existing HOP_*
   prompts; organize the new ones alongside them) so I can edit prompts in one place.

9. **Per-LLM tools + clean, modular codebase.** Give each LLM role only the tools it needs (e.g.
   web search for the Small pipeline). Keep modules cleanly separated so I can change one pipeline or
   prompt without touching the rest.

10. **GitHub-shareable.** A friend should clone, follow the README, and run it with the existing
    scripts. Make sure setup, env (.env.example), and run/share instructions are accurate and current.

# Constraints — what must not break
- **R2 invariant:** the LLM returns only text/labels; no number it emits ever reaches a score. All
  numbers stay in mcda.py and come from the user. Routing and new pipelines must preserve this.
- **Backend stays private** on 127.0.0.1; only the frontend (port 3000) is exposed, via the
  same-origin /api proxy. Web search (item 1) runs server-side; never expose the backend or leak keys.
- **Offline must still work.** MockProvider is the fallback when Ollama (or a search key) is absent —
  a friend without those should still run the app end to end; degrade gracefully, don't hard-fail.
- Keep the auto provider resolution and the Pydantic validate-then-repair pattern.
- Preserve the existing phase flow and `WeightDuel`; don't reintroduce sliders.
- Match existing conventions: provider methods + named prompts in prompts.py + Pydantic schemas.
- Don't commit, push, or expose anything publicly without me asking.

# Approach — analyze before you change
- First read the current state and report what you found: how a query flows today across
  main.py → llm.py → prompts.py → schemas.py → mcda.py, and the concrete seams where the router,
  rolling memory, pipelines, and tone bot must hook in — cite specific functions/lines, not
  generalities. Flag where item 1's web-search tool calling fits the Ollama path.
- Then give me a prioritized plan: the changes ranked by impact, each with a one-line rationale and
  any tradeoff (e.g. how to size question budgets, where rolling-summary state lives, how the
  escalation flag is signaled). Call out anything genuinely ambiguous and let me confirm before
  large or risky edits.
- Implement in focused, incremental steps. Preserve working behavior and the R2 invariant at every
  step; keep the app runnable between steps.
- After changing, verify nothing regressed (existing endpoints/phases work; tsc/type checks pass;
  offline mock path still completes a full session) and tell me exactly what to run to check.

# Deliverables
- Edited files in place, plus any new modules, kept consistent with current structure.
- A short summary of what changed and why, grouped by the 10 items above.
- Updated README / .env.example so a fresh clone runs.

# Success criteria
- A new query is classified into exactly one of the four pipelines, with the right question budget
  (Small hard-capped at 3) and tone; the escalation flag can flip any session into Life Crisis mid-flow.
- Every system prompt lives in prompts.py, named by pipeline/role.
- The rolling summary is maintained, compressed when long, and visibly shapes each next question.
- Two transcripts are kept; the tone bot produces a read at session end and can feed escalation.
- The session ends with a pros/cons recap of every option and the "does this help?" question.
- A clean clone runs via the README; Ollama-absent (mock) runs still complete a full session.
- No number from any LLM reaches a score; backend stays private.

Work token-efficiently:
- Be direct. Skip preamble, filler, and restating the request back to me.
- Don't re-read or re-quote large context you already have — reference it.
- Read narrowly and on demand: target the specific files/sections you need, not whole trees.
- Prefer the smallest change that fully satisfies each requirement.
- Don't repeat work; reuse earlier results instead of regenerating them.
- Match response length to the task — expand only where it genuinely adds value.
```
