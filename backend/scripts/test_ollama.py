"""Manual de-risk check: run the real qwen3:8b path for the two structured hops."""
import asyncio
import json
import os
import sys

os.environ["LLM_PROVIDER"] = "ollama"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.llm import OllamaProvider  # noqa: E402

TEXT = (
    "idk should I take a drop, go to this compromised college, or do a partial "
    "drop — everyone is moving on and I feel stuck"
)


async def main():
    p = OllamaProvider()
    print(">>> HERO HOP (streaming thinking + structured JSON)\n")
    hero = None
    async for ev in p.stream_hero(TEXT):
        t = ev.get("type")
        if t == "think":
            print(ev["text"], end="", flush=True)
        elif t == "stage":
            print(f"\n[STAGE: {ev['name']}]")
        elif t == "result":
            hero = ev["data"]
            if "fallback" in ev:
                print("\n!!! FELL BACK TO MOCK:", ev["fallback"])
    print("\n\n=== HERO RESULT ===")
    print(json.dumps(hero, indent=2, ensure_ascii=False))

    print("\n\n>>> CRITERIA HOP (structured)\n")
    transcript = (
        f"Decision: {hero['decision']}\nRoutes: "
        + ", ".join(f"{r['id']}={r['label']}" for r in hero["routes"])
        + "\nReflections: I keep coming back to the drop, it feels like a real "
        "shot at something better. The college feels like settling. Everyone is "
        "moving on and I feel stuck and behind."
    )
    crit = await p.criteria(transcript)
    print(json.dumps(crit.model_dump(), indent=2, ensure_ascii=False))


asyncio.run(main())
