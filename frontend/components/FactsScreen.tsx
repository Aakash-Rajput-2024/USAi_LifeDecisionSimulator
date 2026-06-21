"use client";

import type { Claim } from "../lib/types";
import { Btn, Card } from "./ui";

// The Small pipeline's facts step (D9). Numbers come from the search tool's
// structured payload and are shown WITH provenance — never scored (R2). The
// model never re-types the number into prose.
export default function FactsScreen({
  accent,
  claims,
  onContinue,
}: {
  accent: string;
  claims: Claim[];
  onContinue: () => void;
}) {
  return (
    <div className="fade-up max-w-2xl mx-auto">
      <h2 className="text-2xl font-semibold tracking-tight">A few facts to ground it.</h2>
      <p className="text-[#8c8189] mt-1.5 text-sm">
        Pulled live so you&apos;re weighing real numbers, not vibes. Each one shows
        where it came from — the AI never invents a figure.
      </p>

      <Card className="mt-5 p-5">
        <div className="space-y-3">
          {claims.map((c, i) => (
            <div key={i} className="flex items-start gap-3">
              <span
                className="mt-1 h-2 w-2 rounded-full shrink-0"
                style={{ background: accent }}
              />
              <div>
                <p className="text-[14px] text-[#4a4348] leading-relaxed">{c.text}</p>
                <span className="text-[11px] text-[#b6aea6]">source · {c.source}</span>
              </div>
            </div>
          ))}
        </div>
      </Card>

      <div className="mt-6 flex justify-end">
        <Btn accent={accent} onClick={onContinue}>
          So where does this leave me? →
        </Btn>
      </div>
    </div>
  );
}
