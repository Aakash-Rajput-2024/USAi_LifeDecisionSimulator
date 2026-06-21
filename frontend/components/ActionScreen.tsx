"use client";

import { useState } from "react";
import { Btn, Card } from "./ui";

export default function ActionScreen({
  accent,
  winnerLabel,
  assumption,
  nextStep,
  onSave,
  onRestart,
}: {
  accent: string;
  winnerLabel: string;
  assumption: string | null;
  nextStep: string;
  onSave: () => Promise<{ revisit_at: string }>;
  onRestart: () => void;
}) {
  const [saved, setSaved] = useState<{ revisit_at: string } | null>(null);
  const [saving, setSaving] = useState(false);

  const save = async () => {
    setSaving(true);
    try {
      const res = await onSave();
      setSaved(res);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fade-up max-w-2xl mx-auto">
      <h2 className="text-2xl font-semibold tracking-tight">One concrete next step.</h2>
      <p className="text-[#8c8189] mt-1.5 text-sm">
        Not &ldquo;decide.&rdquo; The decision isn&apos;t the bottleneck — the
        unverified assumption is. So go close it.
      </p>

      <Card className="mt-5 p-6" style={{ boxShadow: `0 0 0 1px ${accent}22` }}>
        <div className="text-[11px] uppercase tracking-wider text-[#8c8189] mb-2">
          this week
        </div>
        <p className="text-xl font-medium leading-snug">{nextStep}</p>
        {assumption && (
          <p className="mt-3 text-sm text-[#8c8189] leading-relaxed border-l-2 pl-3" style={{ borderColor: accent }}>
            {assumption}
          </p>
        )}
      </Card>

      <Card className="mt-4 p-5">
        <div className="flex items-center justify-between gap-4">
          <div>
            <div className="text-sm font-medium">Decision journal</div>
            <div className="text-[12px] text-[#8c8189] mt-0.5">
              Records what you decided, the weights you set, and the assumption you
              flagged — then nudges you to revisit. It does <i>not</i> claim to
              learn; it just gives <i>you</i> a record to return to.
            </div>
          </div>
          {!saved ? (
            <Btn accent={accent} disabled={saving} onClick={save}>
              {saving ? "saving…" : "Save entry"}
            </Btn>
          ) : (
            <span className="text-sm text-emerald-400 whitespace-nowrap">✓ saved</span>
          )}
        </div>
        {saved && (
          <div className="mt-3 text-[12px] text-[#8c8189] fade-up">
            We&apos;ll prompt you to revisit around{" "}
            <b className="text-[#4a4348]">
              {new Date(saved.revisit_at).toLocaleDateString()}
            </b>{" "}
            — to check the assumption against reality and beat hindsight bias.
          </div>
        )}
      </Card>

      <div
        className="mt-7 rounded-2xl p-5 text-center"
        style={{ background: "rgba(0,0,0,0.03)", border: "1px dashed rgba(0,0,0,0.12)" }}
      >
        <p className="text-sm text-[#4a4348]">
          You weighed <b>{winnerLabel}</b> highest{" "}
          <span style={{ color: accent }}>given the weights you set.</span>
        </p>
        <p className="text-[13px] text-[#8c8189] mt-1">
          No &ldquo;correct answer&rdquo; was ever shown to you. That was the point.
        </p>
        <button
          onClick={onRestart}
          className="mt-4 text-xs text-[#8c8189] hover:text-[#4a4348] transition-colors"
        >
          ↺ start another decision
        </button>
      </div>
    </div>
  );
}
