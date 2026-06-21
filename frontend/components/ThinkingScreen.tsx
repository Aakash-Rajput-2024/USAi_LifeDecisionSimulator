"use client";

import { useEffect, useRef, useState } from "react";
import type { HeroResult } from "../lib/types";
import { Btn, Card, Chip } from "./ui";

const STAGE_LABELS: Record<string, string> = {
  reading: "reading your words",
  "extracting decision": "extracting the real decision",
  "mapping routes": "mapping the routes",
  recovering: "recovering",
};

export default function ThinkingScreen({
  accent,
  thinking,
  stages,
  hero,
  fallback,
  onContinue,
}: {
  accent: string;
  thinking: string;
  stages: string[];
  hero: HeroResult | null;
  fallback?: string;
  onContinue: (keptRouteIds: string[]) => void;
}) {
  const scrollRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [thinking]);

  // Routes the user named are theirs to keep; routes the AI suggests are offered,
  // never forced — they only join the decision if the user adds them.
  const [revealed, setRevealed] = useState(false);
  const [accepted, setAccepted] = useState<Record<string, boolean>>({});
  const allRoutes = hero?.routes ?? [];
  const named = allRoutes.filter((r) => r.user_named);
  const suggested = allRoutes.filter((r) => !r.user_named);
  const keptIds = allRoutes.filter((r) => r.user_named || accepted[r.id]).map((r) => r.id);

  return (
    <div className="fade-up grid gap-5 lg:grid-cols-[1fr_1.1fr]">
      {/* Live reasoning panel */}
      <Card className="p-5">
        <div className="flex items-center gap-2 mb-3">
          <span
            className="pulse-dot h-2 w-2 rounded-full"
            style={{ background: accent }}
          />
          <span className="text-xs font-medium text-[#4a4348] uppercase tracking-wider">
            {hero ? "reasoning (audit trail)" : "thinking, live"}
          </span>
        </div>

        <div className="flex flex-wrap gap-2 mb-4">
          {["reading", "extracting decision", "mapping routes"].map((s) => (
            <Chip key={s} active={stages.includes(s)} accent={accent}>
              {stages.includes(s) ? "✓ " : ""}
              {STAGE_LABELS[s] ?? s}
            </Chip>
          ))}
        </div>

        <div
          ref={scrollRef}
          className="max-h-[360px] overflow-y-auto rounded-xl bg-[#f7f5f0] p-4 text-[13.5px] leading-relaxed text-[#4a4348] font-mono"
        >
          {thinking ? (
            <span>
              {thinking}
              {!hero && <span className="caret" />}
            </span>
          ) : (
            <span className="text-[#b6aea6]">waiting for the model…</span>
          )}
        </div>
        {fallback && (
          <p className="mt-3 text-[11px] text-amber-300/70">
            ⚠ model unavailable — showing the demo structure so the flow
            continues.
          </p>
        )}
      </Card>

      {/* Extracted structure */}
      <div>
        {!hero ? (
          <Card className="p-6 h-full grid place-items-center">
            <div className="text-center text-[#b6aea6] text-sm">
              <div className="text-3xl mb-2">◆</div>
              extracting your decision and the routes…
            </div>
          </Card>
        ) : (
          <div className="fade-up space-y-4">
            <Card className="p-5">
              <div className="text-[11px] uppercase tracking-wider text-[#8c8189] mb-1.5">
                the decision underneath
              </div>
              <p className="text-lg font-medium leading-snug">{hero.decision}</p>
              {hero.deeper_question && (
                <div
                  className="mt-3 rounded-xl p-3 text-sm leading-relaxed"
                  style={{ background: `${accent}14`, border: `1px solid ${accent}33` }}
                >
                  <span className="font-semibold" style={{ color: accent }}>
                    But really:{" "}
                  </span>
                  <span className="text-[#4a4348]">{hero.deeper_question}</span>
                </div>
              )}
            </Card>

            <Card className="p-5">
              <div className="text-[11px] uppercase tracking-wider text-[#8c8189] mb-3">
                the paths you named
              </div>
              <div className="space-y-2.5">
                {named.map((r) => (
                  <div
                    key={r.id}
                    className="flex items-start gap-3 rounded-xl border border-black/[0.06] bg-black/[0.02] p-3"
                  >
                    <span
                      className="mt-0.5 grid place-items-center h-6 min-w-6 rounded-md px-1.5 text-xs font-bold text-white"
                      style={{ background: accent }}
                    >
                      {r.id}
                    </span>
                    <div className="flex-1">
                      <span className="font-medium">{r.label}</span>
                      <p className="text-[13px] text-[#8c8189] mt-0.5">{r.description}</p>
                      {r.contrast && (
                        <p className="text-[12px] italic text-[#a99] mt-1" style={{ color: `${accent}` }}>
                          {r.contrast}
                        </p>
                      )}
                    </div>
                  </div>
                ))}
              </div>

              {suggested.length > 0 && (
                <div className="mt-4 border-t border-black/[0.06] pt-4">
                  {!revealed ? (
                    <button
                      onClick={() => setRevealed(true)}
                      className="w-full rounded-xl border border-dashed px-4 py-3 text-left text-[13px] leading-relaxed transition-colors hover:bg-black/[0.02]"
                      style={{ borderColor: `${accent}55`, color: accent }}
                    >
                      ✨ I also see {suggested.length} path
                      {suggested.length > 1 ? "s" : ""} you didn&apos;t mention. Want a
                      look — or stay with yours? <span className="opacity-70">(nothing&apos;s added unless you say so)</span>
                    </button>
                  ) : (
                    <div className="space-y-2.5">
                      <div className="text-[11px] uppercase tracking-wider text-[#8c8189]">
                        add only what helps
                      </div>
                      {suggested.map((r) => {
                        const on = !!accepted[r.id];
                        return (
                          <div
                            key={r.id}
                            className="flex items-start gap-3 rounded-xl border p-3 transition-colors"
                            style={{
                              borderColor: on ? `${accent}66` : "rgba(0,0,0,0.06)",
                              background: on ? `${accent}0d` : "rgba(0,0,0,0.02)",
                            }}
                          >
                            <span
                              className="mt-0.5 grid place-items-center h-6 min-w-6 rounded-md px-1.5 text-xs font-bold text-white"
                              style={{ background: accent }}
                            >
                              {r.id}
                            </span>
                            <div className="flex-1">
                              <span className="font-medium">{r.label}</span>
                              <p className="text-[13px] text-[#8c8189] mt-0.5">{r.description}</p>
                              {r.contrast && (
                                <p className="text-[12px] italic mt-1" style={{ color: accent }}>{r.contrast}</p>
                              )}
                            </div>
                            <button
                              onClick={() => setAccepted((p) => ({ ...p, [r.id]: !p[r.id] }))}
                              className="shrink-0 rounded-lg px-2.5 py-1 text-[12px] font-semibold transition-colors"
                              style={{
                                background: on ? accent : "transparent",
                                color: on ? "#fff" : accent,
                                border: `1px solid ${accent}`,
                              }}
                            >
                              {on ? "✓ added" : "+ add"}
                            </button>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              )}
            </Card>

            <div className="flex justify-end">
              <Btn accent={accent} onClick={() => onContinue(keptIds)}>
                Live each path, one at a time →
              </Btn>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
