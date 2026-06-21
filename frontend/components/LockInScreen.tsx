"use client";

import type { FailureMode } from "../lib/types";
import { Btn, Card } from "./ui";

// The commit moment (feature 3): surface the worst case ONE more time, then let
// the user lock in with eyes open — so committing isn't followed by a
// demotivating surprise. After this screen, everything is affirming.
export default function LockInScreen({
  accent,
  name,
  winnerLabel,
  assumption,
  failureModes,
  onLockIn,
}: {
  accent: string;
  name: string;
  winnerLabel: string;
  assumption: string | null;
  failureModes: FailureMode[];
  onLockIn: () => void;
}) {
  return (
    <div className="fade-up max-w-2xl mx-auto">
      <h2 className="text-2xl font-semibold tracking-tight">
        {name ? `${name}, this` : "This"} is the moment to commit.
      </h2>
      <p className="text-[#8c8189] mt-1.5 text-sm">
        Given the weights you set,{" "}
        <span className="font-semibold" style={{ color: accent }}>
          {winnerLabel}
        </span>{" "}
        leads. Look the downside in the eye one last time — then choose it with
        clear eyes, not blind optimism.
      </p>

      {failureModes.length > 0 && (
        <Card
          className="mt-5 p-5"
          style={{ background: `${accent}0d`, border: `1px solid ${accent}2a` }}
        >
          <div className="text-[11px] uppercase tracking-wider mb-2" style={{ color: accent }}>
            the worst case you&apos;re accepting
          </div>
          <ul className="space-y-2">
            {failureModes.map((fm, i) => (
              <li key={i} className="flex gap-2 text-[14px] leading-snug text-[#4a4348]">
                <span style={{ color: accent }}>•</span>
                <span>{fm.reason}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}

      {assumption && (
        <p className="mt-4 text-[13px] text-[#8c8189]">
          <span style={{ color: accent }}>it rests on · </span>
          {assumption}
        </p>
      )}

      <Card className="mt-6 p-5" style={{ boxShadow: `0 0 0 1px ${accent}22` }}>
        <p className="text-center text-[15px] text-[#4a4348]">
          You&apos;ve seen the risk and you&apos;re choosing anyway. That&apos;s not
          naïveté — that&apos;s resolve. Nothing is decided for you.
        </p>
        <div className="mt-4 flex items-center justify-center">
          <Btn accent={accent} onClick={onLockIn}>
            Lock in “{winnerLabel}”{name ? `, ${name}` : ""} →
          </Btn>
        </div>
      </Card>
    </div>
  );
}
