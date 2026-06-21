export type Route = {
  id: string;
  label: string;
  description: string;
  user_named: boolean;
  contrast?: string | null;
};

export type HeroResult = {
  decision: string;
  deeper_question: string | null;
  routes: Route[];
};

export type Criterion = { id: string; name: string; evidence: string };
export type HiddenFactor = { name: string; why: string } | null;
export type CriteriaResult = {
  criteria: Criterion[];
  hidden_factor: HiddenFactor;
};

export type GutResult = { gut_route: string; reason: string };

export type FailureMode = { reason: string; early_sign: string };
export type PremortemResult = { failure_modes: FailureMode[] };

export type Flip = {
  from_criterion: string;
  to_criterion: string;
  delta: number | null; // null when no single transfer flips the winner
  challenger: string;
  incumbent: string;
  feasible: boolean;
};

export type ScoreReport = {
  values: Record<string, number>;
  ranking: string[];
  winner: string;
  runner_up: string | null;
  margin: number | null;
  dominant_factor: { criterion: string; contribution: number };
  flip: Flip;
};

// SSE events from the hero hop
export type StreamEvent =
  | { type: "stage"; name: string }
  | { type: "think"; text: string }
  | { type: "result"; data: HeroResult; fallback?: string }
  | { type: "error"; message: string }
  | { type: "done" };

export type Reflection = { route_id: string; question: string; answer: string };

export type Phase =
  | "input"
  | "thinking"
  | "explore"
  | "criteria"
  | "reckoning"
  | "premortem"
  | "action";

// --------------------------------------------------------------------------- //
// Routed pipelines — the step protocol (D8)
// --------------------------------------------------------------------------- //
export type Pipeline = "small" | "medium" | "career" | "crisis";

export type SessionStart = {
  session_id: string;
  detected: Pipeline;
  rationale: string;
  budget: number;
};

export type Claim = { text: string; source: string };
export type ProsConsOption = { label: string; pros: string[]; cons: string[] };

export type Step =
  | { type: "hero" }
  | {
      type: "question";
      text: string;
      route_id: string | null;
      progress: { asked: number; budget: number };
    }
  | { type: "future"; gut_label: string; decision: string }
  | { type: "criteria_review"; criteria: Criterion[]; hidden_factor: HiddenFactor }
  | { type: "scoring"; routes: Route[]; criteria: Criterion[]; gut: GutResult | null }
  | {
      type: "premortem";
      failure_modes: FailureMode[];
      winner_label: string;
      assumption: string | null;
    }
  | { type: "facts"; claims: Claim[] }
  | {
      type: "pros_cons";
      options: ProsConsOption[];
      question: string;
      report: ScoreReport | null;
    }
  | { type: "resources"; message: string; resources: { label: string; href: string }[] }
  | { type: "crisis"; message: string; allow_input: boolean }
  | {
      type: "lockin";
      winner_label: string;
      assumption: string | null;
      failure_modes: FailureMode[];
      route_id: string;
      decision: string;
    }
  | {
      type: "story";
      person: string | null;
      story: string;
      source: string | null;
      relevance: string;
      route_label: string;
    }
  | {
      type: "done";
      report?: ScoreReport | null;
      assumption?: string | null;
      decision?: string;
      next_step?: string | null;
      winner_label?: string | null;
      journal?: { revisit_at?: string } | null;
      facts?: Claim[];
      quote?: string | null;
      quote_author?: string | null;
      name?: string;
    }
  | { type: "error"; message: string };
