"use client";

import { useState } from "react";
import type { Step } from "../lib/types";
import { Btn, Card } from "./ui";

// Crisis terminal (D7). Renders the gentle "crisis" exchange (message + optional
// input) and the terminal "resources" step. Never scores, never weighs options,
// never recommends.
export default function CrisisScreen({
  step,
  onAnswer,
  onRestart,
}: {
  step: Extract<Step, { type: "crisis" } | { type: "resources" }>;
  onAnswer: (answer: string) => void;
  onRestart: () => void;
}) {
  const [val, setVal] = useState("");
  const accent = "#6f8fae"; // muted, calm

  if (step.type === "resources") {
    return (
      <div className="fade-up max-w-xl mx-auto">
        <Card className="p-6">
          <p className="text-[15px] leading-relaxed text-[#4a4348]">{step.message}</p>
          <div className="mt-4 space-y-2">
            {step.resources.map((r, i) => (
              <a
                key={i}
                href={r.href}
                target="_blank"
                rel="noreferrer"
                className="block rounded-xl border border-black/[0.08] bg-[#faf9f6] px-4 py-3 text-sm text-[#4a4348] hover:border-black/20 transition-colors"
              >
                {r.label} ↗
              </a>
            ))}
          </div>
          <div className="mt-6 flex justify-end">
            <Btn variant="ghost" onClick={onRestart}>
              start over
            </Btn>
          </div>
        </Card>
      </div>
    );
  }

  return (
    <div className="fade-up max-w-xl mx-auto">
      <Card className="p-6" style={{ boxShadow: `0 0 0 1px ${accent}22` }}>
        <p className="text-[16px] leading-relaxed text-[#3b353a]">{step.message}</p>
        {step.allow_input && (
          <>
            <textarea
              autoFocus
              value={val}
              onChange={(e) => setVal(e.target.value)}
              rows={3}
              placeholder="take your time…"
              className="mt-4 w-full resize-none rounded-xl border border-black/[0.08] bg-[#faf9f6] px-3.5 py-2.5 text-[14px] leading-relaxed outline-none placeholder:text-[#b6aea6] focus:border-black/15"
            />
            <div className="mt-3 flex justify-end">
              <Btn accent={accent} onClick={() => onAnswer(val.trim() || "…")}>
                Share
              </Btn>
            </div>
          </>
        )}
      </Card>
    </div>
  );
}
