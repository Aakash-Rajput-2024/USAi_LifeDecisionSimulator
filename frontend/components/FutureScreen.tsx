"use client";

import { useState } from "react";
import { Btn, Card } from "./ui";

// Self-authored future projection (feature: see the future of the option by
// yourself). The AI names the path you seem to be leaning toward, but YOU write
// the future — what an ordinary day actually looks like. It's cached and feeds
// the criteria distillation, so what you value is drawn from your own vision.
export default function FutureScreen({
  accent,
  name,
  gutLabel,
  onWrite,
}: {
  accent: string;
  name: string;
  gutLabel: string;
  onWrite: (text: string) => void;
}) {
  const [val, setVal] = useState("");
  return (
    <div className="fade-up max-w-2xl mx-auto">
      <div className="text-[11px] uppercase tracking-wider text-[#8c8189]">
        before we name what matters — picture it
      </div>
      <h2 className="mt-1 text-2xl font-semibold tracking-tight">
        {name ? `${name}, it's` : "It's"} a year into{" "}
        <span style={{ color: accent }}>“{gutLabel}”</span>.
      </h2>
      <p className="text-[#8c8189] mt-1.5 text-sm">
        Not the highlight reel — an ordinary Tuesday. Where do you wake up? What
        does the day hold? What&apos;s the feeling in your chest? Write it in your
        own words — I won&apos;t imagine it for you.
      </p>

      <Card className="mt-5 p-2" style={{ boxShadow: `0 0 0 1px ${accent}22` }}>
        <textarea
          autoFocus
          value={val}
          onChange={(e) => setVal(e.target.value)}
          rows={6}
          placeholder="this time next year, an ordinary day looks like…"
          className="w-full resize-none bg-transparent px-4 py-3 text-[15px] leading-relaxed outline-none placeholder:text-[#b6aea6]"
        />
        <div className="flex items-center justify-between px-3 pb-2 pt-1">
          <button
            onClick={() => onWrite("")}
            className="text-xs text-[#8c8189] hover:text-[#4a4348] transition-colors"
          >
            skip this →
          </button>
          <Btn accent={accent} onClick={() => onWrite(val.trim())}>
            That&apos;s my picture →
          </Btn>
        </div>
      </Card>
    </div>
  );
}
