"use client";

import { useState } from "react";
import { Btn, Card } from "./ui";

const EXAMPLE =
  "idk should I take a drop, go to this compromised college, or do a partial drop — everyone's moving on and I feel stuck";

export default function InputScreen({
  accent,
  name,
  onBegin,
}: {
  accent: string;
  name?: string;
  onBegin: (text: string, why: string) => void;
}) {
  const [text, setText] = useState("");
  const [why, setWhy] = useState("");
  const greet = name?.trim() ? `${name.trim()}, what` : "What";

  return (
    <div className="fade-up">
      <div className="max-w-2xl">
        {name?.trim() && (
          <p className="text-sm font-medium mb-2" style={{ color: accent }}>
            Nice to meet you, {name.trim()}.
          </p>
        )}
        <h1 className="text-3xl sm:text-4xl font-semibold tracking-tight leading-tight">
          {greet} decision is sitting on your chest?
        </h1>
        <p className="mt-3 text-[#8c8189] leading-relaxed">
          Write it the way it actually sounds in your head — messy, unsure, all
          at once. This tool won&apos;t tell you what to do. It helps you see{" "}
          <span className="text-[#4a4348]">what you actually value</span> and the
          one unknown you have to resolve before you decide.
        </p>
      </div>

      <Card className="mt-7 p-2 max-w-2xl">
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={EXAMPLE}
          rows={5}
          className="w-full resize-none bg-transparent px-4 py-3 text-[15px] leading-relaxed outline-none placeholder:text-[#b6aea6]"
        />
        <button
          onClick={() => setText(EXAMPLE)}
          className="px-4 pb-1 text-xs text-[#8c8189] hover:text-[#4a4348] transition-colors"
        >
          ↳ use the example
        </button>

        <div className="mt-1 border-t border-black/[0.06] px-1 pt-1">
          <label className="block px-3 pt-2 text-[11px] uppercase tracking-wider text-[#8c8189]">
            and why does it matter to you right now? <span className="lowercase tracking-normal">(optional, but it sharpens everything)</span>
          </label>
          <textarea
            value={why}
            onChange={(e) => setWhy(e.target.value)}
            placeholder="what's really driving this — the feeling underneath, not the logistics"
            rows={2}
            className="w-full resize-none bg-transparent px-4 py-2 text-[14px] leading-relaxed outline-none placeholder:text-[#b6aea6]"
          />
        </div>

        <div className="flex items-center justify-end px-3 pb-2 pt-1">
          <Btn
            accent={accent}
            disabled={text.trim().length < 4}
            onClick={() => onBegin(text.trim(), why.trim())}
          >
            Begin →
          </Btn>
        </div>
      </Card>

      <div className="mt-6 flex flex-wrap gap-2 max-w-2xl text-[11px] text-[#b6aea6]">
        <span className="rounded-full border border-black/[0.08] px-2.5 py-1">
          🔒 the AI never assigns your values
        </span>
        <span className="rounded-full border border-black/[0.08] px-2.5 py-1">
          🔢 every number is yours or the math&apos;s — never the model&apos;s
        </span>
        <span className="rounded-full border border-black/[0.08] px-2.5 py-1">
          👁 you can audit the reasoning as it streams
        </span>
      </div>
    </div>
  );
}
