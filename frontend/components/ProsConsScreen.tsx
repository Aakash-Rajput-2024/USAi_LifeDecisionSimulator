"use client";

import type { ProsConsOption, ScoreReport } from "../lib/types";
import { Btn, Card } from "./ui";

// The shared closing frame (D11/item 6). For scored pipelines the pros/cons are
// derived from the user's OWN criteria + scores (the LLM only phrases them), and
// it ends on "does this help you make up your mind?" — reframing the result as an
// input, never a verdict.
export default function ProsConsScreen({
  accent,
  options,
  question,
  report,
  onAnswer,
}: {
  accent: string;
  options: ProsConsOption[];
  question: string;
  report: ScoreReport | null;
  onAnswer: (answer: string) => void;
}) {
  return (
    <div className="fade-up max-w-3xl mx-auto">
      <h2 className="text-2xl font-semibold tracking-tight">Laid out side by side.</h2>
      <p className="text-[#8c8189] mt-1.5 text-sm">
        {report
          ? "Drawn straight from the numbers you set — not the model's opinion."
          : "The trade-offs as you described them."}{" "}
        No winner is being handed to you.
      </p>

      <div className="mt-5 grid gap-3 sm:grid-cols-2">
        {options.map((o, i) => (
          <Card key={i} className="p-5">
            <h3 className="font-semibold text-[15px] mb-3">{o.label}</h3>
            <div className="space-y-1.5 mb-3">
              {o.pros.map((p, j) => (
                <div key={j} className="flex items-start gap-2 text-[13px] text-[#4a4348]">
                  <span style={{ color: "#2f9e6e" }}>＋</span>
                  <span>{p}</span>
                </div>
              ))}
            </div>
            <div className="space-y-1.5">
              {o.cons.map((c, j) => (
                <div key={j} className="flex items-start gap-2 text-[13px] text-[#8c8189]">
                  <span style={{ color: "#d9930b" }}>－</span>
                  <span>{c}</span>
                </div>
              ))}
            </div>
          </Card>
        ))}
      </div>

      <Card className="mt-5 p-5" style={{ boxShadow: `0 0 0 1px ${accent}22` }}>
        <p className="text-center text-lg font-medium">{question}</p>
        <div className="mt-4 flex items-center justify-center gap-3">
          <Btn accent={accent} onClick={() => onAnswer("yes, that helps")}>
            Yes — that&apos;s clarifying
          </Btn>
          <Btn variant="ghost" onClick={() => onAnswer("not quite, still unsure")}>
            Not quite
          </Btn>
        </div>
      </Card>
    </div>
  );
}
