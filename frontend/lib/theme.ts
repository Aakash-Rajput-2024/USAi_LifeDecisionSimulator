// Per-route theming. Each route gets a distinct palette so exploring "drop"
// feels different from "college". Gradients are inline styles (Tailwind's JIT
// can't see runtime-built class names), keyed by route position.

export type Palette = {
  name: string;
  accent: string; // hex for text/borders
  accentSoft: string; // rgba for fills
  bg: string; // full-page gradient
  chip: string; // chip background
};

// Light palettes. Each route keeps a distinct mid-tone accent that reads on a
// warm off-white canvas; backgrounds are soft tinted washes over #f4f2ec.
const PALETTES: Palette[] = [
  {
    name: "rose",
    accent: "#e36fac",
    accentSoft: "rgba(227,111,172,0.13)",
    bg: "radial-gradient(1200px 700px at 22% -10%, rgba(227,111,172,0.11), transparent 60%), radial-gradient(900px 600px at 100% 0%, rgba(168,85,247,0.07), transparent 55%), #f4f2ec",
    chip: "rgba(227,111,172,0.13)",
  },
  {
    name: "emerald",
    accent: "#2f9e6e",
    accentSoft: "rgba(47,158,110,0.12)",
    bg: "radial-gradient(1200px 700px at 25% -10%, rgba(47,158,110,0.10), transparent 60%), radial-gradient(900px 600px at 100% 0%, rgba(20,184,166,0.07), transparent 55%), #f4f2ec",
    chip: "rgba(47,158,110,0.12)",
  },
  {
    name: "amber",
    accent: "#d9930b",
    accentSoft: "rgba(217,147,11,0.13)",
    bg: "radial-gradient(1200px 700px at 20% -10%, rgba(217,147,11,0.11), transparent 60%), radial-gradient(900px 600px at 100% 0%, rgba(239,108,68,0.07), transparent 55%), #f4f2ec",
    chip: "rgba(217,147,11,0.13)",
  },
  {
    name: "violet",
    accent: "#8b5cf6",
    accentSoft: "rgba(139,92,246,0.12)",
    bg: "radial-gradient(1200px 700px at 20% -10%, rgba(139,92,246,0.10), transparent 60%), radial-gradient(900px 600px at 100% 0%, rgba(99,102,241,0.07), transparent 55%), #f4f2ec",
    chip: "rgba(139,92,246,0.12)",
  },
  {
    name: "sky",
    accent: "#2e97d6",
    accentSoft: "rgba(46,151,214,0.12)",
    bg: "radial-gradient(1200px 700px at 24% -10%, rgba(46,151,214,0.10), transparent 60%), radial-gradient(900px 600px at 100% 0%, rgba(99,102,241,0.07), transparent 55%), #f4f2ec",
    chip: "rgba(46,151,214,0.12)",
  },
];

export const NEUTRAL_BG =
  "radial-gradient(1100px 700px at 50% -10%, rgba(227,111,172,0.08), transparent 60%), #f4f2ec";

export function paletteFor(index: number): Palette {
  return PALETTES[index % PALETTES.length];
}
