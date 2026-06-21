"use client";

import type { Pipeline } from "../lib/types";
import { Btn, Card } from "./ui";

// The router's pick is surfaced as a confirmable choice (D10) — transparent and
// user-correctable before the conversation commits. A low-side misroute (a big
// decision given the 3-question treatment) is the dangerous direction, so the
// user always gets to dial it up.
const META: Record<Pipeline, { label: string; blurb: string; emoji: string }> = {
  small: { label: "Quick daily call", blurb: "3 questions, I'll pull facts. No scoring.", emoji: "☕" },
  medium: { label: "Months, not years", blurb: "A short reflection, then weigh it out.", emoji: "🍃" },
  career: { label: "Life-shaping", blurb: "The full walk — explore, weigh, pre-mortem.", emoji: "🌋" },
  crisis: { label: "I just need to talk", blurb: "No decision forced. Space and support.", emoji: "🫂" },
};

const ORDER: Pipeline[] = ["small", "medium", "career", "crisis"];

export default function ConfirmScreen({
  accent,
  detected,
  rationale,
  onConfirm,
}: {
  accent: string;
  detected: Pipeline;
  rationale: string;
  onConfirm: (p: Pipeline) => void;
}) {
  return (
    <div className="fade-up max-w-2xl mx-auto">
      <h2 className="text-2xl font-semibold tracking-tight">How big is this, really?</h2>
      <p className="text-[#8c8189] mt-1.5 text-sm">
        I read it as <b className="text-[#4a4348]">{META[detected].label.toLowerCase()}</b> — {rationale}{" "}
        You decide, though. Pick the depth that fits.
      </p>

      <div className="mt-5 grid gap-2.5 sm:grid-cols-2">
        {ORDER.map((p) => {
          const isDetected = p === detected;
          return (
            <button key={p} onClick={() => onConfirm(p)} className="text-left">
              <Card
                className="p-4 h-full transition-all hover:-translate-y-0.5"
                style={
                  isDetected
                    ? { boxShadow: `0 0 0 2px ${accent}, 0 14px 40px ${accent}22` }
                    : undefined
                }
              >
                <div className="flex items-center gap-2">
                  <span className="text-lg">{META[p].emoji}</span>
                  <span className="font-semibold">{META[p].label}</span>
                  {isDetected && (
                    <span
                      className="ml-auto rounded-full px-2 py-0.5 text-[10px] font-semibold"
                      style={{ background: `${accent}22`, color: accent }}
                    >
                      suggested
                    </span>
                  )}
                </div>
                <p className="text-[12.5px] text-[#8c8189] mt-1">{META[p].blurb}</p>
              </Card>
            </button>
          );
        })}
      </div>
    </div>
  );
}
