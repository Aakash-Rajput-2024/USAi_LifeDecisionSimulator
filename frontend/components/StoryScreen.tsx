"use client";

import { Btn, Card } from "./ui";

// Post-lock-in affirmation (feature 4): someone who walked a similar path and
// came out well. Grounded in a real web result when one is found (with a source
// link), otherwise a clearly-illustrative encouragement. Either way, the goal is
// to leave the person feeling less alone in the choice they just made.
export default function StoryScreen({
  accent,
  name,
  person,
  story,
  source,
  relevance,
  routeLabel,
  onContinue,
}: {
  accent: string;
  name: string;
  person: string | null;
  story: string;
  source: string | null;
  relevance: string;
  routeLabel: string;
  onContinue: () => void;
}) {
  return (
    <div className="fade-up max-w-2xl mx-auto">
      <div className="text-[11px] uppercase tracking-wider text-[#8c8189]">
        you chose “{routeLabel}” — you&apos;re in good company
      </div>
      <h2 className="mt-1 text-2xl font-semibold tracking-tight">
        {person ? `${person} walked a path like yours.` : "Others have walked a path like yours."}
      </h2>

      <Card className="mt-5 p-6" style={{ boxShadow: `0 0 0 1px ${accent}22` }}>
        <p className="text-[15px] leading-relaxed text-[#3b353a]">{story}</p>
        <p className="mt-4 text-[13px] text-[#8c8189]">
          <span style={{ color: accent }}>why it&apos;s for you · </span>
          {relevance}
        </p>
        {source && (
          <a
            href={source}
            target="_blank"
            rel="noreferrer"
            className="mt-3 inline-block text-[12px] underline"
            style={{ color: accent }}
          >
            read their story →
          </a>
        )}
      </Card>

      <div className="mt-6 flex justify-end">
        <Btn accent={accent} onClick={onContinue}>
          {name ? `Onward, ${name}` : "Onward"} →
        </Btn>
      </div>
    </div>
  );
}
