"use client";

import { useState } from "react";
import type { CriteriaResult } from "../lib/types";
import { Btn, Card } from "./ui";

type EditCrit = { id: string; name: string; evidence?: string };

function slug(s: string) {
  return s.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "") || "crit";
}

export default function CriteriaScreen({
  accent,
  data,
  onApprove,
}: {
  accent: string;
  data: CriteriaResult;
  onApprove: (criteria: { id: string; name: string }[]) => void;
}) {
  const [crits, setCrits] = useState<EditCrit[]>(
    data.criteria.map((c) => ({ id: c.id || slug(c.name), name: c.name, evidence: c.evidence }))
  );
  const [includeHidden, setIncludeHidden] = useState<boolean | null>(null);

  const rename = (i: number, name: string) =>
    setCrits((cs) => cs.map((c, j) => (j === i ? { ...c, name } : c)));
  const remove = (i: number) => setCrits((cs) => cs.filter((_, j) => j !== i));
  const add = () =>
    setCrits((cs) => [...cs, { id: `custom_${cs.length}`, name: "" }]);

  const finalize = () => {
    const out = crits
      .filter((c) => c.name.trim())
      .map((c) => ({ id: c.id, name: c.name.trim() }));
    if (data.hidden_factor && includeHidden) {
      out.push({
        id: `hidden_${slug(data.hidden_factor.name)}`,
        name: data.hidden_factor.name,
      });
    }
    onApprove(out);
  };

  const ready =
    crits.filter((c) => c.name.trim()).length >= 2 &&
    (!data.hidden_factor || includeHidden !== null);

  return (
    <div className="fade-up max-w-2xl mx-auto">
      <h2 className="text-2xl font-semibold tracking-tight">
        Here&apos;s what you actually seem to care about.
      </h2>
      <p className="text-[#8c8189] mt-1.5 text-sm">
        The AI proposed these from your own words — but{" "}
        <span className="text-[#4a4348]">you own the list.</span> Rename, cut, or
        add. Nothing is locked until you say so.
      </p>

      <Card className="mt-5 p-5">
        <div className="space-y-2.5">
          {crits.map((c, i) => (
            <div key={i} className="flex items-center gap-2">
              <span
                className="h-2 w-2 rounded-full shrink-0"
                style={{ background: accent }}
              />
              <input
                value={c.name}
                onChange={(e) => rename(i, e.target.value)}
                placeholder="name this criterion…"
                className="flex-1 rounded-lg border border-black/[0.08] bg-[#faf9f6] px-3 py-2 text-sm outline-none focus:border-black/15"
              />
              {c.evidence && (
                <span
                  className="hidden sm:block text-[11px] text-[#b6aea6] max-w-[40%] truncate"
                  title={c.evidence}
                >
                  “{c.evidence}”
                </span>
              )}
              <button
                onClick={() => remove(i)}
                className="text-[#b6aea6] hover:text-rose-400 px-1.5 text-lg leading-none"
                title="remove"
              >
                ×
              </button>
            </div>
          ))}
        </div>
        <button
          onClick={add}
          className="mt-3 text-xs text-[#8c8189] hover:text-[#4a4348] transition-colors"
        >
          + add a criterion the AI missed
        </button>
      </Card>

      {data.hidden_factor && (
        <Card
          className="mt-4 p-5"
          style={{ background: `${accent}10`, border: `1px solid ${accent}33` }}
        >
          <div className="text-[11px] uppercase tracking-wider mb-1" style={{ color: accent }}>
            ✨ a factor you didn&apos;t mention
          </div>
          <p className="text-[15px] font-medium">{data.hidden_factor.name}</p>
          <p className="text-sm text-[#4a4348] mt-1 leading-relaxed">
            {data.hidden_factor.why}
          </p>
          <div className="mt-3 flex items-center gap-2">
            <span className="text-sm text-[#4a4348]">Include it?</span>
            <Btn
              variant={includeHidden === true ? "primary" : "soft"}
              accent={accent}
              onClick={() => setIncludeHidden(true)}
            >
              Yes, add it
            </Btn>
            <Btn
              variant={includeHidden === false ? "primary" : "soft"}
              accent={includeHidden === false ? accent : undefined}
              onClick={() => setIncludeHidden(false)}
            >
              No, skip
            </Btn>
          </div>
        </Card>
      )}

      <div className="mt-6 flex justify-end">
        <Btn accent={accent} disabled={!ready} onClick={finalize}>
          Lock the criteria → the Reckoning
        </Btn>
      </div>
    </div>
  );
}
