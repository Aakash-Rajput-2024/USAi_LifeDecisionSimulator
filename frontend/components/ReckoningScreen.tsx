"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { fetchScore } from "../lib/api";
import type { GutResult, HeroResult, ScoreReport } from "../lib/types";
import { Btn, Card } from "./ui";

type Crit = { id: string; name: string };
type Phase = "weigh" | "score" | "reveal";

// Example "user" allocations for the walkthrough — clearly the user's numbers,
// never an AI inference. Canonical criteria get a hand-built spread; anything
// else gets a rotating spread so every criterion favours a different route.
const CANON: Record<string, number[]> = {
  security: [15, 45, 25, 15],
  growth: [42, 20, 18, 20],
  autonomy: [40, 12, 20, 28],
  social: [12, 45, 28, 15],
  belonging: [12, 45, 28, 15],
};

// Cap how many head-to-heads we ask one-by-one — with 5–6 criteria the full
// pairwise set explodes (C(6,2)=15). Unasked pairs count as "even", and the
// running tally + "rest are even" escape keep the user in control.
const MAX_COMPARISONS = 6;

// Fraction of a head-to-head awarded to the LEFT criterion.
const SCALE: { f: number; label: string }[] = [
  { f: 0.95, label: "much more" },
  { f: 0.72, label: "a bit more" },
  { f: 0.5, label: "they're even" },
  { f: 0.28, label: "a bit more" },
  { f: 0.05, label: "much more" },
];

export default function ReckoningScreen({
  accent,
  hero,
  criteria,
  gut,
  why = "",
  future = "",
  onLockIn,
}: {
  accent: string;
  hero: HeroResult;
  criteria: Crit[];
  gut: GutResult | null;
  why?: string;
  future?: string;
  onLockIn: (args: {
    report: ScoreReport;
    scores: Record<string, Record<string, number>>;
    weights: Record<string, number>;
    gutRoute: string | null;
  }) => void;
}) {
  const routes = hero.routes;
  const routeLabel = useMemo(
    () => Object.fromEntries(routes.map((r) => [r.id, r.label])),
    [routes]
  );
  const critName = useMemo(
    () => Object.fromEntries(criteria.map((c) => [c.id, c.name])),
    [criteria]
  );

  const [phase, setPhase] = useState<Phase>("weigh");

  // --- scoring (route × criterion) ---
  const evenScore = Math.round(100 / routes.length);
  const [scores, setScores] = useState<Record<string, Record<string, number>>>(() => {
    const s: Record<string, Record<string, number>> = {};
    for (const c of criteria) {
      s[c.id] = {};
      for (const r of routes) s[c.id][r.id] = evenScore;
    }
    return s;
  });

  // --- weights, elicited one head-to-head at a time ---
  const pairs = useMemo(() => {
    const ps: [string, string][] = [];
    for (let i = 0; i < criteria.length; i++)
      for (let j = i + 1; j < criteria.length; j++) ps.push([criteria[i].id, criteria[j].id]);
    return ps;
  }, [criteria]);
  // The subset we actually walk one-by-one (the rest stay "even").
  const askPairs = useMemo(() => pairs.slice(0, MAX_COMPARISONS), [pairs]);
  const key = (a: string, b: string) => `${a}|${b}`;
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [pairIdx, setPairIdx] = useState(0);

  const computeWeights = useMemo(() => {
    return (ans: Record<string, number>): Record<string, number> => {
      const pts: Record<string, number> = Object.fromEntries(criteria.map((c) => [c.id, 0]));
      for (const [a, b] of pairs) {
        const f = ans[key(a, b)] ?? 0.5; // unanswered pairs count as even
        pts[a] += f;
        pts[b] += 1 - f;
      }
      const tot = Object.values(pts).reduce((x, y) => x + y, 0) || 1;
      return Object.fromEntries(criteria.map((c) => [c.id, Math.round((pts[c.id] / tot) * 100)]));
    };
  }, [criteria, pairs]);
  const weights = useMemo(() => computeWeights(answers), [answers, computeWeights]);

  const [report, setReport] = useState<ScoreReport | null>(null);
  const [gutRoute, setGutRoute] = useState<string | null>(gut?.gut_route ?? null);
  const [gutConfirmed, setGutConfirmed] = useState(false);

  // Debounced authoritative score from the deterministic backend.
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      try {
        const rep = await fetchScore(routes.map((r) => r.id), weights, scores);
        setReport(rep);
      } catch {
        /* keep last good report */
      }
    }, 110);
    return () => {
      if (timer.current) clearTimeout(timer.current);
    };
  }, [scores, weights, routes]);

  const setScore = (cid: string, rid: string, v: number) =>
    setScores((prev) => ({ ...prev, [cid]: { ...prev[cid], [rid]: clamp(v) } }));

  const prefill = () => {
    const s: Record<string, Record<string, number>> = {};
    criteria.forEach((c, ci) => {
      const vec = CANON[c.id] ?? CANON[c.id.replace(/^hidden_/, "")] ?? rotating(ci, routes.length);
      s[c.id] = {};
      routes.forEach((r, ri) => {
        s[c.id][r.id] = vec[ri] ?? Math.round(45 / Math.max(routes.length - 1, 1));
      });
    });
    setScores(s);
  };
  const resetEven = () => {
    const s: Record<string, Record<string, number>> = {};
    for (const c of criteria) {
      s[c.id] = {};
      for (const r of routes) s[c.id][r.id] = evenScore;
    }
    setScores(s);
  };

  const answerPair = (frac: number) => {
    const [a, b] = askPairs[pairIdx];
    setAnswers((prev) => ({ ...prev, [key(a, b)]: frac }));
    if (pairIdx < askPairs.length - 1) setPairIdx(pairIdx + 1);
    else setPhase("score");
  };

  const standings = [...criteria].sort((x, y) => weights[y.id] - weights[x.id]);
  const maxV = report ? Math.max(...Object.values(report.values), 0.0001) : 1;

  return (
    <div className="fade-up max-w-3xl mx-auto">
      <Stepper phase={phase} accent={accent} />
      <Grounding why={why} future={future} accent={accent} show={phase !== "reveal"} />

      {phase === "weigh" && (
        <WeighPhase
          accent={accent}
          pairs={askPairs}
          pairIdx={pairIdx}
          critName={critName}
          answers={answers}
          standings={standings}
          weights={weights}
          onAnswer={answerPair}
          onBack={() => setPairIdx((i) => Math.max(0, i - 1))}
          onSkipRest={() => setPhase("score")}
        />
      )}

      {phase === "score" && (
        <ScorePhase
          accent={accent}
          routes={routes}
          criteria={criteria}
          scores={scores}
          setScore={setScore}
          prefill={prefill}
          resetEven={resetEven}
          onBack={() => setPhase("weigh")}
          onNext={() => setPhase("reveal")}
        />
      )}

      {phase === "reveal" && (
        <RevealPhase
          accent={accent}
          report={report}
          routes={routes}
          routeLabel={routeLabel}
          critName={critName}
          maxV={maxV}
          gut={gut}
          gutRoute={gutRoute}
          setGutRoute={setGutRoute}
          gutConfirmed={gutConfirmed}
          setGutConfirmed={setGutConfirmed}
          onBack={() => setPhase("score")}
          onLockIn={() =>
            report && onLockIn({ report, scores, weights, gutRoute: gutConfirmed ? gutRoute : null })
          }
        />
      )}
    </div>
  );
}

// --------------------------------------------------------------------------- //
function Stepper({ phase, accent }: { phase: Phase; accent: string }) {
  const steps: { key: Phase; label: string }[] = [
    { key: "weigh", label: "Weigh what matters" },
    { key: "score", label: "Score each path" },
    { key: "reveal", label: "See where it lands" },
  ];
  const idx = steps.findIndex((s) => s.key === phase);
  return (
    <div className="flex items-center justify-center gap-2 mb-5">
      {steps.map((s, i) => (
        <div key={s.key} className="flex items-center gap-2">
          <span
            className="grid place-items-center h-5 w-5 rounded-full text-[10px] font-bold"
            style={{ background: i <= idx ? accent : "rgba(0,0,0,0.08)", color: i <= idx ? "#fff" : "#b6aea6" }}
          >
            {i < idx ? "✓" : i + 1}
          </span>
          <span className="text-[12px]" style={{ color: i === idx ? "#3b353a" : "#b6aea6" }}>
            {s.label}
          </span>
          {i < steps.length - 1 && <span className="text-black/15 mx-1">·</span>}
        </div>
      ))}
    </div>
  );
}

function Grounding({ why, future, accent, show }: { why: string; future: string; accent: string; show: boolean }) {
  if (!show || (!why.trim() && !future.trim())) return null;
  return (
    <div className="mb-4 rounded-xl p-3 text-[12.5px] leading-relaxed" style={{ background: `${accent}0b`, border: `1px solid ${accent}22` }}>
      {why.trim() && (
        <p className="text-[#6e646b]">
          <span style={{ color: accent }} className="font-semibold">why this matters · </span>
          {why.trim()}
        </p>
      )}
      {future.trim() && (
        <p className="text-[#6e646b] mt-1">
          <span style={{ color: accent }} className="font-semibold">your year-out picture · </span>
          {future.trim()}
        </p>
      )}
    </div>
  );
}

// --------------------------------------------------------------------------- //
function WeighPhase({
  accent,
  pairs,
  pairIdx,
  critName,
  answers,
  standings,
  weights,
  onAnswer,
  onBack,
  onSkipRest,
}: {
  accent: string;
  pairs: [string, string][];
  pairIdx: number;
  critName: Record<string, string>;
  answers: Record<string, number>;
  standings: Crit[];
  weights: Record<string, number>;
  onAnswer: (frac: number) => void;
  onBack: () => void;
  onSkipRest: () => void;
}) {
  const cur = pairs[pairIdx];
  if (!cur) return null;
  const [a, b] = cur;
  const curAns = answers[`${a}|${b}`];

  return (
    <div className="fade-up">
      <Card className="p-6" style={{ boxShadow: `0 0 0 1px ${accent}22, 0 20px 60px ${accent}12` }}>
        <div className="flex items-center justify-between mb-5">
          <span className="text-[11px] uppercase tracking-wider text-[#8c8189]">
            comparison {pairIdx + 1} of {pairs.length}
          </span>
          {pairIdx > 0 && (
            <button onClick={onBack} className="text-[11px] text-[#8c8189] hover:text-[#3b353a]">
              ← back
            </button>
          )}
        </div>

        <p className="text-center text-[13px] text-[#8c8189] mb-4">
          one at a time — which of these matters more to you?
        </p>
        <div className="flex items-center justify-center gap-3 mb-6">
          <span className="text-lg font-semibold text-[#3b353a] max-w-[40%] text-right leading-tight">{critName[a]}</span>
          <span className="text-[#b6aea6] text-xs">vs</span>
          <span className="text-lg font-semibold text-[#3b353a] max-w-[40%] leading-tight">{critName[b]}</span>
        </div>

        <div className="grid grid-cols-5 gap-1.5">
          {SCALE.map((s, k) => {
            const active = curAns !== undefined && Math.abs(curAns - s.f) < 1e-6;
            const lean = k < 2 ? critName[a] : k > 2 ? critName[b] : "";
            return (
              <button
                key={k}
                onClick={() => onAnswer(s.f)}
                className="rounded-xl border px-1 py-3 text-center transition-colors"
                style={{
                  borderColor: active ? accent : "rgba(0,0,0,0.08)",
                  background: active ? `${accent}14` : "transparent",
                  color: active ? accent : "#8c8189",
                }}
              >
                <div className="text-[11px] font-medium leading-tight">{s.label}</div>
                {lean && <div className="mt-1 text-[9px] opacity-70 leading-tight truncate">{lean}</div>}
              </button>
            );
          })}
        </div>

        <div className="mt-4 text-center">
          <button onClick={onSkipRest} className="text-[11px] text-[#8c8189] hover:text-[#3b353a]">
            the rest feel even — take me to scoring →
          </button>
        </div>
      </Card>

      {/* slim running tally */}
      <div className="mt-4 px-1">
        <div className="text-[10px] uppercase tracking-wider text-[#8c8189] mb-2">how your weights are landing</div>
        <div className="space-y-1.5">
          {standings.map((c) => (
            <div key={c.id}>
              <div className="flex items-center justify-between text-[12px] mb-0.5">
                <span className="text-[#4a4348] max-w-[70%] truncate">{c.name}</span>
                <span className="text-[#8c8189] tabular-nums">{weights[c.id]}%</span>
              </div>
              <div className="h-1.5 rounded-full bg-black/[0.05] overflow-hidden">
                <div className="h-full rounded-full transition-all duration-500" style={{ width: `${weights[c.id]}%`, background: accent }} />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

// --------------------------------------------------------------------------- //
function ScorePhase({
  accent,
  routes,
  criteria,
  scores,
  setScore,
  prefill,
  resetEven,
  onBack,
  onNext,
}: {
  accent: string;
  routes: HeroResult["routes"];
  criteria: Crit[];
  scores: Record<string, Record<string, number>>;
  setScore: (cid: string, rid: string, v: number) => void;
  prefill: () => void;
  resetEven: () => void;
  onBack: () => void;
  onNext: () => void;
}) {
  return (
    <div className="fade-up">
      <Card className="p-6" style={{ boxShadow: `0 0 0 1px ${accent}22` }}>
        <div className="flex items-center justify-between mb-2">
          <h3 className="text-lg font-semibold">Score each path</h3>
          <div className="flex gap-1.5">
            <button onClick={prefill} className="text-[11px] rounded-md border border-black/[0.08] px-2 py-1 text-[#8c8189] hover:text-[#3b353a]">⚡ example</button>
            <button onClick={resetEven} className="text-[11px] rounded-md border border-black/[0.08] px-2 py-1 text-[#8c8189] hover:text-[#3b353a]">reset</button>
          </div>
        </div>
        <p className="text-[12px] text-[#8c8189] mb-4">
          For each thing you care about, split 100 points across the paths. It forces the trade-off — and every number here is yours.
        </p>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-[#8c8189] text-[11px] align-bottom">
                <th className="text-left font-normal pb-1.5">criterion</th>
                {routes.map((r) => (
                  <th key={r.id} className="font-normal pb-1.5 px-1" title={r.label}>
                    <div className="mx-auto max-w-[72px] truncate text-[11px] font-medium text-[#4a4348]">{r.label}</div>
                    <div className="text-[9px] text-[#b6aea6]">{r.id}</div>
                  </th>
                ))}
                <th className="font-normal pb-1.5 pl-1">Σ</th>
              </tr>
            </thead>
            <tbody>
              {criteria.map((c) => {
                const sum = routes.reduce((acc, r) => acc + (scores[c.id]?.[r.id] ?? 0), 0);
                return (
                  <tr key={c.id}>
                    <td className="py-1 pr-2 text-[#4a4348] max-w-[140px] truncate">{c.name}</td>
                    {routes.map((r) => (
                      <td key={r.id} className="px-1 py-1">
                        <input
                          type="number"
                          min={0}
                          max={100}
                          value={scores[c.id]?.[r.id] ?? 0}
                          onChange={(e) => setScore(c.id, r.id, parseInt(e.target.value || "0", 10))}
                          className="w-12 rounded-md border border-black/[0.08] bg-[#faf9f6] px-1.5 py-1 text-center text-[13px] outline-none focus:border-black/20"
                        />
                      </td>
                    ))}
                    <td className="pl-1 text-center text-[11px] font-medium" style={{ color: Math.abs(sum - 100) <= 1 ? "#34d399" : "#fbbf24" }}>{sum}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>
      <div className="mt-4 flex items-center justify-between">
        <button onClick={onBack} className="text-[12px] text-[#8c8189] hover:text-[#3b353a]">← back to weighing</button>
        <Btn accent={accent} onClick={onNext}>See where it lands →</Btn>
      </div>
    </div>
  );
}

// --------------------------------------------------------------------------- //
function RevealPhase({
  accent,
  report,
  routes,
  routeLabel,
  critName,
  maxV,
  gut,
  gutRoute,
  setGutRoute,
  gutConfirmed,
  setGutConfirmed,
  onBack,
  onLockIn,
}: {
  accent: string;
  report: ScoreReport | null;
  routes: HeroResult["routes"];
  routeLabel: Record<string, string>;
  critName: Record<string, string>;
  maxV: number;
  gut: GutResult | null;
  gutRoute: string | null;
  setGutRoute: (id: string) => void;
  gutConfirmed: boolean;
  setGutConfirmed: (v: boolean) => void;
  onBack: () => void;
  onLockIn: () => void;
}) {
  const flipSentence = (() => {
    if (!report) return null;
    const f = report.flip;
    if (!f.feasible) return "No single small trade-off between two priorities changes the leader — your result is robust.";
    return (
      <>
        Move <b style={{ color: accent }}>~{(f.delta ?? 0).toFixed(1)} points</b> from{" "}
        <b>{critName[f.from_criterion] ?? f.from_criterion}</b> toward{" "}
        <b>{critName[f.to_criterion] ?? f.to_criterion}</b> and{" "}
        <b>{routeLabel[f.challenger] ?? f.challenger}</b> overtakes{" "}
        <b>{routeLabel[f.incumbent] ?? f.incumbent}</b>.
      </>
    );
  })();

  const gapMessage = (() => {
    if (!report || !gutConfirmed || !gutRoute) return null;
    if (gutRoute === report.winner)
      return { tone: "agree", text: "Your head and your gut point the same way — a quiet kind of confidence." };
    return { tone: "gap", text: `Your weights point to ${routeLabel[report.winner]}, but your gut leaned toward ${routeLabel[gutRoute]}. What does ${routeLabel[gutRoute]} encode that you haven't put into a number yet?` };
  })();

  return (
    <Card className="fade-up p-5" style={{ boxShadow: `0 0 0 1px ${accent}22` }}>
      <div className="grid gap-5 lg:grid-cols-[1.2fr_1fr]">
        <div>
          <div className="text-[11px] uppercase tracking-wider text-[#8c8189] mb-3">given the weights you set</div>
          <div className="space-y-2.5">
            {report &&
              report.ranking.map((rid, i) => {
                const v = report.values[rid];
                const isWinner = rid === report.winner;
                return (
                  <div key={rid}>
                    <div className="flex items-center justify-between text-[13px] mb-1">
                      <span className={isWinner ? "font-semibold" : "text-[#4a4348]"}>{i === 0 && "▸ "}{routeLabel[rid]}</span>
                      <span className="tabular-nums text-[#8c8189]">{(v * 100).toFixed(1)}</span>
                    </div>
                    <div className="h-2.5 rounded-full bg-black/[0.04] overflow-hidden">
                      <div className="h-full rounded-full transition-all duration-500" style={{ width: `${(v / maxV) * 100}%`, background: isWinner ? accent : "rgba(0,0,0,0.22)" }} />
                    </div>
                  </div>
                );
              })}
          </div>
          {report && report.runner_up && (
            <p className="mt-3 text-[12px] text-[#8c8189]">
              {routeLabel[report.winner]} leads {routeLabel[report.runner_up]} by{" "}
              <b className="text-[#4a4348]">{((report.margin ?? 0) * 100).toFixed(1)}</b> — {(report.margin ?? 1) < 0.05 ? "a hair." : "with room."}
            </p>
          )}
        </div>

        <div className="space-y-3">
          {report && (
            <>
              <div className="rounded-xl p-3" style={{ background: `${accent}12`, border: `1px solid ${accent}30` }}>
                <div className="text-[11px] uppercase tracking-wider text-[#8c8189] mb-0.5">your dominant factor</div>
                <div className="text-sm">
                  <b style={{ color: accent }}>{critName[report.dominant_factor.criterion] ?? report.dominant_factor.criterion}</b> is carrying {routeLabel[report.winner]} more than anything else.
                </div>
              </div>
              <div className="rounded-xl p-3 bg-black/[0.025] border border-black/[0.08]">
                <div className="text-[11px] uppercase tracking-wider text-[#8c8189] mb-0.5">what flips your decision</div>
                <div className="text-sm text-[#4a4348] leading-relaxed">{flipSentence}</div>
              </div>
            </>
          )}
        </div>
      </div>

      {gut && (
        <div className="mt-5 border-t border-black/[0.06] pt-4">
          {!gutConfirmed ? (
            <div className="flex flex-col sm:flex-row sm:items-center gap-3">
              <p className="text-sm text-[#4a4348] flex-1">
                It sounded like you were leaning toward <b>{routeLabel[gut.gut_route] ?? gut.gut_route}</b> — {gut.reason} Right?
              </p>
              <div className="flex items-center gap-2">
                <select value={gutRoute ?? ""} onChange={(e) => setGutRoute(e.target.value)} className="rounded-lg border border-black/[0.08] bg-[#faf9f6] px-2.5 py-1.5 text-sm outline-none">
                  {routes.map((r) => (
                    <option key={r.id} value={r.id} className="bg-white">{r.label}</option>
                  ))}
                </select>
                <Btn variant="soft" accent={accent} onClick={() => setGutConfirmed(true)}>confirm</Btn>
              </div>
            </div>
          ) : (
            gapMessage && (
              <div className="rounded-xl p-3 text-sm leading-relaxed" style={{ background: gapMessage.tone === "gap" ? "rgba(251,113,133,0.10)" : "rgba(52,211,153,0.10)", border: `1px solid ${gapMessage.tone === "gap" ? "rgba(251,113,133,0.30)" : "rgba(52,211,153,0.30)"}` }}>
                {gapMessage.tone === "gap" ? "🪞 " : "✓ "}{gapMessage.text}
              </div>
            )
          )}
        </div>
      )}

      <div className="mt-5 flex items-center justify-between">
        <button onClick={onBack} className="text-[12px] text-[#8c8189] hover:text-[#3b353a]">← adjust</button>
        <Btn accent={accent} disabled={!report} onClick={onLockIn}>Lock it in — how could this go wrong? →</Btn>
      </div>
    </Card>
  );
}

function clamp(v: number) {
  if (Number.isNaN(v)) return 0;
  return Math.max(0, Math.min(100, v));
}

function rotating(critIndex: number, n: number): number[] {
  const dom = critIndex % n;
  const others = n > 1 ? Math.round(45 / (n - 1)) : 0;
  return Array.from({ length: n }, (_, j) => (j === dom ? 55 : others));
}
