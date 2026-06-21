"use client";

import { useState } from "react";
import { Btn, Card } from "./ui";

// The warm first beat (feature 6): ask what to call the person before anything
// else, so the rest of the flow can address them by name and feel like a
// conversation rather than a form.
export default function NameScreen({
  accent,
  onSubmit,
}: {
  accent: string;
  onSubmit: (name: string) => void;
}) {
  const [name, setName] = useState("");
  const submit = () => onSubmit(name.trim());

  return (
    <div className="fade-up">
      <div className="max-w-2xl">
        <h1 className="text-3xl sm:text-4xl font-semibold tracking-tight leading-tight">
          Hi. Before we start — what should I call you?
        </h1>
        <p className="mt-3 text-[#8c8189] leading-relaxed">
          No account, no tracking — just a name, so this feels less like a form and
          more like someone thinking it through <span className="text-[#4a4348]">with you</span>.
        </p>
      </div>

      <Card className="mt-7 p-2 max-w-md">
        <input
          autoFocus
          value={name}
          onChange={(e) => setName(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") submit();
          }}
          placeholder="your first name"
          className="w-full bg-transparent px-4 py-3 text-[15px] outline-none placeholder:text-[#b6aea6]"
        />
        <div className="flex items-center justify-between px-3 pb-2 pt-1">
          <button
            onClick={() => onSubmit("")}
            className="text-xs text-[#8c8189] hover:text-[#4a4348] transition-colors"
          >
            rather not say →
          </button>
          <Btn accent={accent} onClick={submit}>
            Continue →
          </Btn>
        </div>
      </Card>
    </div>
  );
}
