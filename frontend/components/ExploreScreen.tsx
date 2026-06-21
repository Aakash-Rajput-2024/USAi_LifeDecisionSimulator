"use client";

import { useEffect, useMemo, useState } from "react";
import type { HeroResult, Reflection } from "../lib/types";
import { paletteFor } from "../lib/theme";
import { Btn, Card } from "./ui";

function questionsFor(route: HeroResult["routes"][number]): string[] {
  const qs: string[] = [];
  qs.push(
    route.user_named
      ? "Why did you think of taking this route?"
      : "You didn't name this one. What made you skip it — what didn't you see in it?"
  );
  if (route.contrast) {
    const c = route.contrast.trim();
    qs.push(
      c.toLowerCase().startsWith("how would you feel")
        ? c
        : `How would you feel while ${c}`
    );
  }
  qs.push("What would have to be true for this to be the right call?");
  return qs;
}

export default function ExploreScreen({
  hero,
  onRouteChange,
  onDone,
}: {
  hero: HeroResult;
  onRouteChange: (index: number) => void;
  onDone: (reflections: Reflection[]) => void;
}) {
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const route = hero.routes[index];
  const palette = paletteFor(index);
  const questions = useMemo(() => questionsFor(route), [route]);

  useEffect(() => {
    onRouteChange(index);
  }, [index, onRouteChange]);

  const setAnswer = (q: string, v: string) =>
    setAnswers((a) => ({ ...a, [`${route.id}::${q}`]: v }));

  const collect = (): Reflection[] => {
    const out: Reflection[] = [];
    for (const r of hero.routes) {
      for (const q of questionsFor(r)) {
        const v = answers[`${r.id}::${q}`];
        if (v && v.trim()) out.push({ route_id: r.id, question: q, answer: v.trim() });
      }
    }
    return out;
  };

  const isLast = index === hero.routes.length - 1;

  return (
    <div className="fade-up max-w-2xl mx-auto" key={route.id}>
      {/* route position dots */}
      <div className="flex items-center justify-center gap-1.5 mb-6">
        {hero.routes.map((r, i) => (
          <span
            key={r.id}
            className="h-1.5 rounded-full transition-all"
            style={{
              width: i === index ? 28 : 8,
              background: i === index ? palette.accent : "rgba(0,0,0,0.18)",
            }}
          />
        ))}
      </div>

      <Card className="p-6" style={{ boxShadow: `0 0 0 1px ${palette.accent}22, 0 20px 60px ${palette.accent}14` }}>
        <div className="flex items-center gap-2 mb-1">
          <span
            className="grid place-items-center h-7 rounded-md px-2 text-sm font-bold text-white"
            style={{ background: palette.accent }}
          >
            {route.id}
          </span>
          {!route.user_named && (
            <span
              className="rounded-full px-2 py-0.5 text-[10px] font-semibold"
              style={{ background: `${palette.accent}22`, color: palette.accent }}
            >
              ✨ a path you didn&apos;t name
            </span>
          )}
        </div>
        <h2 className="text-2xl font-semibold tracking-tight">{route.label}</h2>
        <p className="text-[#8c8189] mt-1 text-sm">{route.description}</p>

        <div className="mt-5 space-y-4">
          {questions.map((q, qi) => (
            <div key={qi}>
              <label className="block text-sm text-[#4a4348] mb-1.5">{q}</label>
              <textarea
                value={answers[`${route.id}::${q}`] ?? ""}
                onChange={(e) => setAnswer(q, e.target.value)}
                rows={2}
                placeholder="say it plainly…"
                className="w-full resize-none rounded-xl border border-black/[0.08] bg-[#faf9f6] px-3.5 py-2.5 text-[14px] leading-relaxed outline-none placeholder:text-[#b6aea6] focus:border-black/15"
              />
            </div>
          ))}
        </div>
      </Card>

      <div className="mt-5 flex items-center justify-between">
        <Btn
          variant="ghost"
          disabled={index === 0}
          onClick={() => setIndex((i) => Math.max(0, i - 1))}
        >
          ← back
        </Btn>
        <span className="text-xs text-[#b6aea6]">
          path {index + 1} of {hero.routes.length} · answers optional
        </span>
        {isLast ? (
          <Btn accent={palette.accent} onClick={() => onDone(collect())}>
            Distill what matters →
          </Btn>
        ) : (
          <Btn accent={palette.accent} onClick={() => setIndex((i) => i + 1)}>
            Next path →
          </Btn>
        )}
      </div>
    </div>
  );
}
