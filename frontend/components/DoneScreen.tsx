"use client";

import type { Step } from "../lib/types";
import { Btn, Card } from "./ui";

// Terminal screen for the scored + small pipelines. Scored pipelines auto-save a
// journal entry server-side; this surfaces the winner (as an INPUT, not a
// verdict), the assumption it hinges on, and the one concrete next step.
export default function DoneScreen({
  accent,
  step,
  onRestart,
}: {
  accent: string;
  step: Extract<Step, { type: "done" }>;
  onRestart: () => void;
}) {
  const scored = !!step.report;
  const name = (step.name ?? "").trim();
  return (
    <div className="fade-up max-w-2xl mx-auto">
      <Card className="p-6" style={{ boxShadow: `0 0 0 1px ${accent}22` }}>
        {scored ? (
          <>
            <div className="text-[11px] uppercase tracking-wider text-[#8c8189]">
              {name ? `${name}, given the weights you set` : "given the weights you set"}
            </div>
            <h2 className="mt-1 text-2xl font-semibold tracking-tight">
              {step.winner_label ?? "Your leading route"} leads —{" "}
              <span className="text-[#8c8189] font-normal">not a verdict, an input.</span>
            </h2>
            {step.assumption && (
              <div
                className="mt-4 rounded-xl p-4 text-[14px] leading-relaxed"
                style={{ background: `${accent}12`, border: `1px solid ${accent}30` }}
              >
                <span className="font-semibold" style={{ color: accent }}>
                  The hinge ·{" "}
                </span>
                {step.assumption}
              </div>
            )}
          </>
        ) : (
          <>
            <h2 className="text-2xl font-semibold tracking-tight">
              It&apos;s your call{name ? `, ${name}` : ""}.
            </h2>
            <p className="mt-1 text-[#8c8189] text-sm">
              No score, no winner — just the trade-offs, a little clearer than before.
            </p>
          </>
        )}

        {step.next_step && (
          <div className="mt-4 rounded-xl bg-black/[0.025] border border-black/[0.08] p-4">
            <div className="text-[11px] uppercase tracking-wider text-[#8c8189] mb-1">
              one concrete next step
            </div>
            <p className="text-[14px] text-[#4a4348] leading-relaxed">{step.next_step}</p>
          </div>
        )}

        <div className="mt-6 flex items-center justify-between">
          <span className="text-[12px] text-[#b6aea6]">
            {step.journal?.revisit_at
              ? `saved · we'll nudge you to revisit on ${new Date(
                  step.journal.revisit_at
                ).toLocaleDateString()}`
              : "nothing was decided for you"}
          </span>
          <Btn accent={accent} onClick={onRestart}>
            Another decision →
          </Btn>
        </div>
      </Card>

      {step.quote && (
        <figure
          className="mt-5 rounded-2xl p-6 text-center"
          style={{ background: `${accent}10`, border: `1px solid ${accent}26` }}
        >
          <blockquote className="text-[16px] leading-relaxed text-[#3b353a] italic">
            “{step.quote}”
          </blockquote>
          {step.quote_author && (
            <figcaption className="mt-2 text-[12px] uppercase tracking-wider" style={{ color: accent }}>
              — {step.quote_author}
            </figcaption>
          )}
        </figure>
      )}
    </div>
  );
}
