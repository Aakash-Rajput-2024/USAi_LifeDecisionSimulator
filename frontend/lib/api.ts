import type {
  CriteriaResult,
  GutResult,
  HeroResult,
  Pipeline,
  PremortemResult,
  Reflection,
  ScoreReport,
  SessionStart,
  Step,
  StreamEvent,
} from "./types";

// Default to same-origin (""), so calls go to /api/* and are proxied to the
// backend by app/api/[...path]/route.ts. This makes the app shareable over a
// single port. Override with NEXT_PUBLIC_API_BASE to hit a backend directly.
const API = process.env.NEXT_PUBLIC_API_BASE ?? "";

export async function getHealth(): Promise<{ status: string; provider: string }> {
  const r = await fetch(`${API}/api/health`);
  return r.json();
}

/** Hero hop (Hop A): stream thinking + stage events, resolve with HeroResult. */
export async function streamHero(
  text: string,
  onEvent: (ev: StreamEvent) => void
): Promise<{ hero: HeroResult | null; fallback?: string }> {
  const res = await fetch(`${API}/api/decision/start`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  if (!res.body) throw new Error("no stream body");
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  let hero: HeroResult | null = null;
  let fallback: string | undefined;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    const parts = buf.split("\n\n");
    buf = parts.pop() ?? "";
    for (const part of parts) {
      const line = part.trim();
      if (!line.startsWith("data:")) continue;
      const ev = JSON.parse(line.slice(5).trim()) as StreamEvent & {
        fallback?: string;
      };
      onEvent(ev);
      if (ev.type === "result") {
        hero = ev.data;
        fallback = (ev as { fallback?: string }).fallback;
      }
    }
  }
  return { hero, fallback };
}

type ReflectionPayload = {
  decision: string;
  routes: { id: string; label: string; description: string }[];
  reflections: Reflection[];
};

export async function fetchCriteria(
  p: ReflectionPayload
): Promise<CriteriaResult> {
  const r = await fetch(`${API}/api/criteria`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(p),
  });
  return r.json();
}

export async function fetchGut(p: ReflectionPayload): Promise<GutResult> {
  const r = await fetch(`${API}/api/gut`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(p),
  });
  return r.json();
}

export async function fetchScore(
  routes: string[],
  weights: Record<string, number>,
  scores: Record<string, Record<string, number>>
): Promise<ScoreReport> {
  const r = await fetch(`${API}/api/score`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ routes, weights, scores }),
  });
  return r.json();
}

export async function fetchAssumption(flip: {
  feasible: boolean;
  from_name?: string;
  to_name?: string;
  delta?: number | null;
  winner_label?: string;
  challenger_label?: string;
}): Promise<{ assumption: string }> {
  const r = await fetch(`${API}/api/assumption`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(flip),
  });
  return r.json();
}

export async function fetchPremortem(
  decision: string,
  route_label: string,
  route_desc: string
): Promise<PremortemResult> {
  const r = await fetch(`${API}/api/premortem`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ decision, route_label, route_desc }),
  });
  return r.json();
}

// --------------------------------------------------------------------------- //
// Routed pipelines — the step protocol (D8)
// --------------------------------------------------------------------------- //
export async function startSession(text: string, name = "", why = ""): Promise<SessionStart> {
  const r = await fetch(`${API}/api/session/start`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, name, why }),
  });
  return r.json();
}

export async function confirmSession(
  session_id: string,
  pipeline: Pipeline
): Promise<Step> {
  const r = await fetch(`${API}/api/session/confirm`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id, pipeline }),
  });
  return r.json();
}

export async function turn(
  session_id: string,
  answer = "",
  data: Record<string, unknown> | null = null
): Promise<Step> {
  const r = await fetch(`${API}/api/turn`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id, answer, data }),
  });
  return r.json();
}

/** Hero hop for a routed session (GET SSE). Stores decision+routes server-side. */
export async function streamSessionHero(
  session_id: string,
  onEvent: (ev: StreamEvent) => void
): Promise<{ hero: HeroResult | null; fallback?: string }> {
  const res = await fetch(`${API}/api/session/${session_id}/hero`);
  if (!res.body) throw new Error("no stream body");
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  let hero: HeroResult | null = null;
  let fallback: string | undefined;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    const parts = buf.split("\n\n");
    buf = parts.pop() ?? "";
    for (const part of parts) {
      const line = part.trim();
      if (!line.startsWith("data:")) continue;
      const ev = JSON.parse(line.slice(5).trim()) as StreamEvent & { fallback?: string };
      onEvent(ev);
      if (ev.type === "result") {
        hero = ev.data;
        fallback = (ev as { fallback?: string }).fallback;
      }
    }
  }
  return { hero, fallback };
}

export async function saveJournal(entry: {
  decision: string;
  criteria: { id: string; name: string }[];
  weights: Record<string, number>;
  scores: Record<string, Record<string, number>>;
  winner: string;
  assumption: string | null;
  gut_route: string | null;
  next_step: string | null;
}): Promise<{ id: number; created_at: string; revisit_at: string }> {
  const r = await fetch(`${API}/api/journal`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(entry),
  });
  return r.json();
}
