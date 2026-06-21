"use client";

import { useState } from "react";
import { Btn, Card } from "./ui";

// One adaptive question at a time (D5/item 4). The backend generates each next
// question from the rolling summary + the previous answer, so the user feels
// heard — the frontend just renders whatever it's handed.
export default function QuestionScreen({
  accent,
  text,
  routeId,
  asked,
  budget,
  onAnswer,
}: {
  accent: string;
  text: string;
  routeId: string | null;
  asked: number;
  budget: number;
  onAnswer: (answer: string) => void;
}) {
  const [val, setVal] = useState("");
  return (
    <div className="fade-up max-w-2xl mx-auto" key={`${asked}-${text}`}>
      <div className="flex items-center justify-center gap-1.5 mb-6">
        {Array.from({ length: Math.max(budget, asked) }).map((_, i) => (
          <span
            key={i}
            className="h-1.5 rounded-full transition-all"
            style={{
              width: i === asked - 1 ? 28 : 8,
              background: i < asked ? accent : "rgba(0,0,0,0.18)",
            }}
          />
        ))}
      </div>

      <Card className="p-6" style={{ boxShadow: `0 0 0 1px ${accent}22, 0 20px 60px ${accent}14` }}>
        <div className="flex items-center gap-2 mb-3 text-[11px] uppercase tracking-wider text-[#8c8189]">
          {routeId && (
            <span
              className="grid place-items-center h-5 rounded px-1.5 text-[11px] font-bold text-white"
              style={{ background: accent }}
            >
              {routeId}
            </span>
          )}
          question {asked} of ~{budget}
        </div>
        <h2 className="text-xl font-medium leading-snug">{text}</h2>
        <textarea
          autoFocus
          value={val}
          onChange={(e) => setVal(e.target.value)}
          rows={3}
          placeholder="say it plainly… (or skip)"
          className="mt-4 w-full resize-none rounded-xl border border-black/[0.08] bg-[#faf9f6] px-3.5 py-2.5 text-[14px] leading-relaxed outline-none placeholder:text-[#b6aea6] focus:border-black/15"
        />
        <div className="mt-3 flex items-center justify-between">
          <button
            onClick={() => onAnswer("")}
            className="text-xs text-[#8c8189] hover:text-[#4a4348] transition-colors"
          >
            skip this one →
          </button>
          <Btn accent={accent} onClick={() => onAnswer(val.trim())}>
            Continue →
          </Btn>
        </div>
      </Card>
    </div>
  );
}
