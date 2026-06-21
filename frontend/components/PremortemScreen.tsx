"use client";

import type { PremortemResult } from "../lib/types";
import { Btn, Card } from "./ui";

export default function PremortemScreen({
  accent,
  name,
  winnerLabel,
  assumption,
  premortem,
  loading,
  onContinue,
}: {
  accent: string;
  name?: string;
  winnerLabel: string;
  assumption: string | null;
  premortem: PremortemResult | null;
  loading: boolean;
  onContinue: () => void;
}) {
  return (
    <div className="fade-up max-w-2xl mx-auto">
      {/* The hinge — assumption (LLM phrases the deterministic result) */}
      <Card className="p-5" style={{ background: `${accent}10`, border: `1px solid ${accent}33` }}>
        <div className="text-[11px] uppercase tracking-wider mb-1" style={{ color: accent }}>
          the one thing it rests on
        </div>
        {assumption ? (
          <p className="text-lg font-medium leading-snug">{assumption}</p>
        ) : (
          <div className="h-6 w-3/4 rounded bg-black/[0.05] animate-pulse" />
        )}
      </Card>

      {/* Pre-mortem (#3) — prospective hindsight, advisory only */}
      <div className="mt-6">
        <h2 className="text-2xl font-semibold tracking-tight">
          {name?.trim() ? `${name.trim()}, it's` : "It's"} two years later. {winnerLabel} went badly.
        </h2>
        <p className="text-[#8c8189] mt-1.5 text-sm">
          Not a prediction — a way to surface risk before you&apos;re committed.
          If it failed, here&apos;s the most likely <i>why</i>, and the early
          sign to watch for now.
        </p>
      </div>

      <div className="mt-4 space-y-3">
        {loading || !premortem ? (
          [0, 1].map((i) => (
            <Card key={i} className="p-4">
              <div className="h-5 w-2/3 rounded bg-black/[0.05] animate-pulse mb-2" />
              <div className="h-4 w-1/2 rounded bg-black/[0.035] animate-pulse" />
            </Card>
          ))
        ) : (
          premortem.failure_modes.map((fm, i) => (
            <Card key={i} className="p-4 fade-up">
              <div className="flex gap-3">
                <span
                  className="grid place-items-center h-6 w-6 rounded-full text-xs font-bold shrink-0 mt-0.5"
                  style={{ background: `${accent}22`, color: accent }}
                >
                  {i + 1}
                </span>
                <div>
                  <p className="text-[15px] font-medium leading-snug">{fm.reason}</p>
                  <p className="text-[13px] text-[#8c8189] mt-1.5">
                    <span style={{ color: accent }}>early sign · </span>
                    {fm.early_sign}
                  </p>
                </div>
              </div>
            </Card>
          ))
        )}
      </div>

      <div className="mt-6 flex justify-end">
        <Btn accent={accent} disabled={loading || !premortem} onClick={onContinue}>
          So what do I do this week? →
        </Btn>
      </div>
    </div>
  );
}
