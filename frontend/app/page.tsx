"use client";

import { useCallback, useEffect, useState } from "react";
import {
  confirmSession,
  getHealth,
  startSession,
  streamSessionHero,
  turn,
} from "../lib/api";
import { NEUTRAL_BG, paletteFor } from "../lib/theme";
import type { HeroResult, Pipeline, Step } from "../lib/types";
import ConfirmScreen from "../components/ConfirmScreen";
import CriteriaScreen from "../components/CriteriaScreen";
import CrisisScreen from "../components/CrisisScreen";
import DoneScreen from "../components/DoneScreen";
import FactsScreen from "../components/FactsScreen";
import FutureScreen from "../components/FutureScreen";
import InputScreen from "../components/InputScreen";
import LockInScreen from "../components/LockInScreen";
import NameScreen from "../components/NameScreen";
import PremortemScreen from "../components/PremortemScreen";
import ProsConsScreen from "../components/ProsConsScreen";
import QuestionScreen from "../components/QuestionScreen";
import ReckoningScreen from "../components/ReckoningScreen";
import StoryScreen from "../components/StoryScreen";
import ThinkingScreen from "../components/ThinkingScreen";
import { Card, Shell } from "../components/ui";

type UIState = "name" | "input" | "confirm" | "thinking" | "loading" | "step";

const ACCENT: Record<Pipeline, string> = {
  career: paletteFor(2).accent, // amber
  medium: paletteFor(1).accent, // emerald
  small: paletteFor(4).accent, // sky
  crisis: "#6f8fae", // muted/calm
};

const BG: Record<Pipeline, string> = {
  career: paletteFor(2).bg,
  medium: paletteFor(1).bg,
  small: paletteFor(4).bg,
  crisis: "radial-gradient(1100px 700px at 50% -10%, rgba(111,143,174,0.10), transparent 60%), #f1f3f5",
};

// Best-effort mapping onto the decorative 7-step lotus rail.
function phaseFor(ui: UIState, step: Step | null): string {
  if (ui === "name" || ui === "input" || ui === "confirm") return "input";
  if (ui === "thinking") return "thinking";
  if (!step) return "input";
  switch (step.type) {
    case "question":
    case "facts":
      return "explore";
    case "future":
      return "explore";
    case "criteria_review":
      return "criteria";
    case "scoring":
      return "reckoning";
    case "premortem":
    case "lockin":
      return "premortem";
    default:
      return "action";
  }
}

export default function Page() {
  const [provider, setProvider] = useState("");
  const [ui, setUi] = useState<UIState>("name");
  const [name, setName] = useState("");
  const [why, setWhy] = useState("");
  const [future, setFuture] = useState("");
  const [sessionId, setSessionId] = useState("");
  const [pipeline, setPipeline] = useState<Pipeline>("career");
  const [detected, setDetected] = useState<Pipeline>("career");
  const [rationale, setRationale] = useState("");
  const [step, setStep] = useState<Step | null>(null);

  // hero stream
  const [thinking, setThinking] = useState("");
  const [stages, setStages] = useState<string[]>([]);
  const [hero, setHero] = useState<HeroResult | null>(null);
  const [heroFallback, setHeroFallback] = useState<string | undefined>();

  useEffect(() => {
    getHealth().then((h) => setProvider(h.provider)).catch(() => setProvider("mock"));
  }, []);

  const accent = ACCENT[pipeline];
  const bg = ui === "input" ? NEUTRAL_BG : BG[pipeline];

  // ---- flow ----
  const runHero = useCallback(async (sid: string) => {
    setUi("thinking");
    setThinking("");
    setStages([]);
    setHero(null);
    setHeroFallback(undefined);
    await streamSessionHero(sid, (ev) => {
      if (ev.type === "think") setThinking((t) => t + ev.text);
      else if (ev.type === "stage")
        setStages((s) => (s.includes(ev.name) ? s : [...s, ev.name]));
      else if (ev.type === "result") {
        setHero(ev.data);
        if ((ev as { fallback?: string }).fallback)
          setHeroFallback((ev as { fallback?: string }).fallback);
      }
    });
  }, []);

  const handleEntry = useCallback(
    async (sid: string, p: Pipeline, first: Step) => {
      setPipeline(p);
      if (first.type === "hero") {
        await runHero(sid);
      } else {
        setStep(first);
        setUi("step");
      }
    },
    [runHero]
  );

  const begin = useCallback(
    async (text: string, whyText = "") => {
      setUi("loading");
      setWhy(whyText);
      const r = await startSession(text, name, whyText);
      setSessionId(r.session_id);
      setDetected(r.detected);
      setRationale(r.rationale);
      // A safety-routed crisis shouldn't be greeted with a "how big is this?" menu.
      if (r.detected === "crisis") {
        const first = await confirmSession(r.session_id, "crisis");
        await handleEntry(r.session_id, "crisis", first);
      } else {
        setPipeline(r.detected);
        setUi("confirm");
      }
    },
    [handleEntry, name]
  );

  const confirm = useCallback(
    async (p: Pipeline) => {
      setUi("loading");
      const first = await confirmSession(sessionId, p);
      await handleEntry(sessionId, p, first);
    },
    [sessionId, handleEntry]
  );

  const advance = useCallback(
    async (answer = "", data: Record<string, unknown> | null = null) => {
      setUi("loading");
      const next = await turn(sessionId, answer, data);
      setStep(next);
      setUi("step");
    },
    [sessionId]
  );

  const restart = useCallback(() => {
    setUi("input"); // keep the name — go straight back to the decision prompt
    setSessionId("");
    setStep(null);
    setHero(null);
    setThinking("");
    setStages([]);
    setPipeline("career");
  }, []);

  // ---- render ----
  return (
    <Shell bg={bg} phase={phaseFor(ui, step)} accent={accent} provider={provider}>
      {ui === "name" && (
        <NameScreen
          accent={paletteFor(0).accent}
          onSubmit={(n) => {
            setName(n);
            setUi("input");
          }}
        />
      )}

      {ui === "input" && (
        <InputScreen accent={paletteFor(0).accent} name={name} onBegin={begin} />
      )}

      {ui === "loading" && <Loader accent={accent} label="thinking…" />}

      {ui === "confirm" && (
        <ConfirmScreen
          accent={accent}
          detected={detected}
          rationale={rationale}
          onConfirm={confirm}
        />
      )}

      {ui === "thinking" && (
        <ThinkingScreen
          accent={accent}
          thinking={thinking}
          stages={stages}
          hero={hero}
          fallback={heroFallback}
          onContinue={(kept) => advance("", { kept_routes: kept })}
        />
      )}

      {ui === "step" && step && <StepView />}
    </Shell>
  );

  function StepView() {
    if (!step) return null;
    switch (step.type) {
      case "question":
        return (
          <QuestionScreen
            accent={accent}
            text={step.text}
            routeId={step.route_id}
            asked={step.progress.asked}
            budget={step.progress.budget}
            onAnswer={(a) => advance(a)}
          />
        );
      case "future":
        return (
          <FutureScreen
            accent={accent}
            name={name}
            gutLabel={step.gut_label}
            onWrite={(text) => {
              setFuture(text);
              advance(text);
            }}
          />
        );
      case "criteria_review":
        return (
          <CriteriaScreen
            accent={accent}
            data={{ criteria: step.criteria, hidden_factor: step.hidden_factor }}
            onApprove={(crits) => advance("", { criteria: crits })}
          />
        );
      case "scoring":
        return (
          <ReckoningScreen
            accent={accent}
            hero={{ decision: "", deeper_question: null, routes: step.routes }}
            criteria={step.criteria}
            gut={step.gut}
            why={why}
            future={future}
            onLockIn={({ scores, weights, gutRoute }) =>
              advance("", { weights, scores, gut_route: gutRoute })
            }
          />
        );
      case "premortem":
        return (
          <PremortemScreen
            accent={accent}
            name={name}
            winnerLabel={step.winner_label}
            assumption={step.assumption}
            premortem={{ failure_modes: step.failure_modes }}
            loading={false}
            onContinue={() => advance("")}
          />
        );
      case "facts":
        return <FactsScreen accent={accent} claims={step.claims} onContinue={() => advance("")} />;
      case "pros_cons":
        return (
          <ProsConsScreen
            accent={accent}
            options={step.options}
            question={step.question}
            report={step.report}
            onAnswer={(a) => advance(a)}
          />
        );
      case "lockin":
        return (
          <LockInScreen
            accent={accent}
            name={name}
            winnerLabel={step.winner_label}
            assumption={step.assumption}
            failureModes={step.failure_modes}
            onLockIn={() => advance("", { route_id: step.route_id })}
          />
        );
      case "story":
        return (
          <StoryScreen
            accent={accent}
            name={name}
            person={step.person}
            story={step.story}
            source={step.source}
            relevance={step.relevance}
            routeLabel={step.route_label}
            onContinue={() => advance("")}
          />
        );
      case "crisis":
      case "resources":
        return <CrisisScreen step={step} onAnswer={(a) => advance(a)} onRestart={restart} />;
      case "done":
        return <DoneScreen accent={accent} step={step} onRestart={restart} />;
      case "error":
        return (
          <Card className="p-8 max-w-lg mx-auto text-center">
            <p className="text-[#8c8189] text-sm">Something went sideways: {step.message}</p>
            <button onClick={restart} className="mt-4 text-sm underline text-[#4a4348]">
              start over
            </button>
          </Card>
        );
      default:
        return null;
    }
  }
}

function Loader({ accent, label }: { accent: string; label: string }) {
  return (
    <Card className="p-10 max-w-xl mx-auto grid place-items-center fade-up">
      <div className="text-center">
        <div
          className="mx-auto mb-4 h-8 w-8 rounded-full border-2 border-white/15 animate-spin"
          style={{ borderTopColor: accent }}
        />
        <p className="text-sm text-white/55">{label}</p>
      </div>
    </Card>
  );
}
