"use client";

import React from "react";

export function Card({
  children,
  className = "",
  style,
}: {
  children: React.ReactNode;
  className?: string;
  style?: React.CSSProperties;
}) {
  return (
    <div
      className={`rounded-2xl border border-black/[0.07] bg-white shadow-[0_14px_40px_rgba(74,67,72,0.10)] ${className}`}
      style={style}
    >
      {children}
    </div>
  );
}

export function Btn({
  children,
  onClick,
  disabled,
  variant = "primary",
  accent,
  className = "",
}: {
  children: React.ReactNode;
  onClick?: () => void;
  disabled?: boolean;
  variant?: "primary" | "ghost" | "soft";
  accent?: string;
  className?: string;
}) {
  const base =
    "inline-flex items-center justify-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold transition-all disabled:opacity-40 disabled:cursor-not-allowed";
  if (variant === "ghost") {
    return (
      <button
        onClick={onClick}
        disabled={disabled}
        className={`${base} border border-black/10 bg-white text-[#6e646b] hover:bg-black/[0.03] ${className}`}
      >
        {children}
      </button>
    );
  }
  if (variant === "soft") {
    return (
      <button
        onClick={onClick}
        disabled={disabled}
        className={`${base} ${className}`}
        style={{
          background: accent ? `${accent}1f` : "rgba(0,0,0,0.04)",
          color: accent ?? "#6e646b",
          border: `1px solid ${accent ?? "rgba(0,0,0,0.10)"}40`,
        }}
      >
        {children}
      </button>
    );
  }
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className={`${base} text-white hover:brightness-[1.04] active:scale-[0.98] ${className}`}
      style={{
        background: accent ?? "#e36fac",
        boxShadow: `0 8px 18px ${accent ?? "#e36fac"}40`,
      }}
    >
      {children}
    </button>
  );
}

export function Chip({
  children,
  active,
  accent,
}: {
  children: React.ReactNode;
  active?: boolean;
  accent?: string;
}) {
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium transition-all"
      style={{
        background: active ? accent ?? "rgba(0,0,0,0.06)" : "rgba(0,0,0,0.04)",
        color: active ? "#fff" : "#8c8189",
        border: "1px solid rgba(0,0,0,0.06)",
      }}
    >
      {children}
    </span>
  );
}

const PHASES: { key: string; label: string }[] = [
  { key: "input", label: "Decision" },
  { key: "thinking", label: "Reasoning" },
  { key: "explore", label: "Explore" },
  { key: "criteria", label: "Criteria" },
  { key: "reckoning", label: "Reckoning" },
  { key: "premortem", label: "Pre-mortem" },
  { key: "action", label: "Action" },
];

const RAIL_TITLES: Record<string, [string, string]> = {
  input: ["Plant the", "decision."],
  thinking: ["Let it", "unfold."],
  explore: ["Sit with", "each path."],
  criteria: ["Name what", "matters."],
  reckoning: ["Weigh what", "you value."],
  premortem: ["Test the", "leading route."],
  action: ["In full", "bloom."],
};

export function StepRail({ phase, accent }: { phase: string; accent: string }) {
  const idx = PHASES.findIndex((p) => p.key === phase);
  return (
    <div className="flex items-center gap-2 flex-wrap">
      {PHASES.map((p, i) => (
        <div key={p.key} className="flex items-center gap-2">
          <div className="flex items-center gap-1.5">
            <span
              className="grid place-items-center h-5 w-5 rounded-full text-[10px] font-bold transition-all"
              style={{
                background: i <= idx ? accent : "rgba(0,0,0,0.06)",
                color: i <= idx ? "#fff" : "#b6aea6",
              }}
            >
              {i < idx ? "✓" : i + 1}
            </span>
            <span
              className="text-[11px] tracking-wide"
              style={{ color: i === idx ? "#3b353a" : "#b6aea6" }}
            >
              {p.label}
            </span>
          </div>
          {i < PHASES.length - 1 && <span className="text-black/15 text-xs">·</span>}
        </div>
      ))}
    </div>
  );
}

/** A lotus whose 7 petals (one per phase) bloom as the journey progresses. */
export function LotusRail({ phase }: { phase: string }) {
  const idx = Math.max(0, PHASES.findIndex((p) => p.key === phase));
  const isAction = phase === "action";
  const open = isAction ? 7 : idx; // fully open petals
  const current = isAction ? -1 : idx; // the glowing, in-progress petal
  const [t1, t2] = RAIL_TITLES[phase] ?? RAIL_TITLES.input;
  const caption = open === 0 ? "Not yet planted" : `${open} of 7 petals open`;

  const N = 7;
  const petals = Array.from({ length: N }, (_, i) => {
    let fill: string;
    let stroke: string | undefined;
    let opacity = 1;
    if (i < open) {
      fill = "url(#petalBloom)";
    } else if (i === current) {
      fill = "#f7b7d6";
      stroke = "#e36fac";
    } else {
      fill = "#e9d6df";
      stroke = "#e6cbd8";
      opacity = 0.55;
    }
    const deg = -84 + i * (168 / (N - 1));
    return (
      <ellipse
        key={i}
        cx={120}
        cy={122}
        rx={27}
        ry={78}
        fill={fill}
        stroke={stroke}
        strokeWidth={stroke ? 1.5 : 0}
        opacity={opacity}
        transform={`rotate(${deg} 120 200)`}
      />
    );
  });

  return (
    <div
      className="sticky top-6 flex flex-col rounded-3xl border border-black/[0.05] p-6 overflow-hidden"
      style={{
        background: "linear-gradient(180deg, #eaf4ec 0%, #f3eff0 55%, #f7e7ee 100%)",
        minHeight: 540,
      }}
    >
      <div className="flex items-center gap-2">
        <span className="h-2.5 w-2.5 rounded-full bg-[#e08cb8]" />
        <span className="text-[12px] font-semibold tracking-[0.12em] text-[#b07a95]">
          LIVE THE PATH
        </span>
      </div>
      <h2 className="mt-4 text-[26px] font-bold leading-tight text-[#4a4348]">
        {t1}
        <br />
        {t2}
      </h2>

      <div className="relative mt-auto grid place-items-center">
        <svg viewBox="0 0 240 330" className="w-full max-w-[260px]">
          <circle cx={120} cy={120} r={92} fill="#fbeff5" opacity={0.7} />
          <rect x={116} y={200} width={8} height={108} rx={4} fill="#9cc2a4" />
          <ellipse cx={72} cy={300} rx={48} ry={17} fill="#bfd9c4" />
          <ellipse cx={172} cy={306} rx={48} ry={17} fill="#cde2d1" />
          <defs>
            <linearGradient id="petalBloom" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#f6c8dd" />
              <stop offset="100%" stopColor="#e589b5" />
            </linearGradient>
          </defs>
          {petals}
          <circle
            cx={120}
            cy={200}
            r={17}
            fill={open === 0 ? "#f1e2c9" : "#f6d479"}
            stroke={open === 0 ? "#e3d0b0" : "#edbf4d"}
            strokeWidth={1.5}
          />
        </svg>
      </div>

      <p className="mt-2 text-[13px] font-medium text-[#9a8a92]">{caption}</p>
    </div>
  );
}

export function Shell({
  bg,
  children,
  phase,
  accent,
  provider,
}: {
  bg: string;
  children: React.ReactNode;
  phase: string;
  accent: string;
  provider?: string;
}) {
  return (
    <div className="min-h-screen w-full theme-bg" style={{ background: bg }}>
      <div className="mx-auto max-w-6xl px-4 sm:px-6 py-6 flex gap-6">
        <aside className="hidden lg:block w-[300px] shrink-0">
          <LotusRail phase={phase} />
        </aside>

        <main className="flex-1 min-w-0">
          <header className="flex items-center justify-between gap-4 mb-6">
            <div className="flex items-center gap-2.5 lg:hidden">
              <span className="h-2.5 w-2.5 rounded-full bg-[#e08cb8]" />
              <div>
                <div className="text-sm font-semibold tracking-tight text-[#3b353a]">
                  Live the Path
                </div>
                <div className="text-[11px] text-[#b6aea6] -mt-0.5">
                  structure your reasoning · never the answer
                </div>
              </div>
            </div>
            <div className="hidden lg:block text-[11px] text-[#b6aea6]">
              structure your reasoning · never the answer
            </div>
            {provider && (() => {
              // The provider name can be "ollama", "mock", or the cloud chain
              // e.g. "cloud[groq]→ollama→mock". Anything that isn't plain mock is
              // a live model — don't mislabel cloud as "demo / offline mode".
              const live = provider !== "mock" && provider !== "";
              const label = provider.startsWith("cloud")
                ? "cloud reasoning model"
                : provider.startsWith("ollama")
                ? "local reasoning model"
                : live
                ? "live reasoning model"
                : "demo / offline mode";
              return (
                <Chip>
                  <span
                    className="pulse-dot inline-block h-1.5 w-1.5 rounded-full"
                    style={{ background: live ? "#3e9a6e" : "#d9930b" }}
                  />
                  {label}
                </Chip>
              );
            })()}
          </header>

          <div className="mb-6 lg:hidden">
            <StepRail phase={phase} accent={accent} />
          </div>

          {children}
        </main>
      </div>
    </div>
  );
}
