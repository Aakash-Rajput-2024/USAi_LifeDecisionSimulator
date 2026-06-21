"""End-to-end integration test against the LIVE server (real Ollama path).

Mirrors exactly what the browser does, hop by hop, so we exercise the real
FastAPI + qwen3:8b production path — not the in-process mock.
"""
import asyncio
import json

import httpx

BASE = "http://localhost:8000"
TEXT = (
    "idk should I take a drop, go to this compromised college, or do a partial "
    "drop — everyone's moving on and I feel stuck"
)


async def main():
    async with httpx.AsyncClient(timeout=180) as c:
        # 1) hero hop via SSE
        print("1) HERO HOP (SSE, real thinking stream)")
        hero = None
        think_chars = 0
        stages = []
        async with c.stream(
            "POST", f"{BASE}/api/decision/start", json={"text": TEXT}
        ) as resp:
            async for line in resp.aiter_lines():
                if not line.startswith("data:"):
                    continue
                ev = json.loads(line[5:].strip())
                if ev["type"] == "think":
                    think_chars += len(ev["text"])
                elif ev["type"] == "stage":
                    stages.append(ev["name"])
                elif ev["type"] == "result":
                    hero = ev["data"]
        print(f"   stages={stages}  thinking_chars={think_chars}")
        print(f"   decision: {hero['decision'][:80]}…")
        print(f"   routes: {[r['id']+':'+r['label'] for r in hero['routes']]}")
        unseen = [r['label'] for r in hero['routes'] if not r['user_named']]
        print(f"   surfaced unseen routes: {unseen}")

        payload = {
            "decision": hero["decision"],
            "routes": [
                {"id": r["id"], "label": r["label"], "description": r["description"]}
                for r in hero["routes"]
            ],
            "reflections": [
                {"route_id": hero["routes"][0]["id"], "question": "Why this route?",
                 "answer": "I keep coming back to it, it feels like a real shot at something better."},
            ],
        }

        # 2) criteria + gut
        print("\n2) CRITERIA + GUT")
        crit = (await c.post(f"{BASE}/api/criteria", json=payload)).json()
        gut = (await c.post(f"{BASE}/api/gut", json=payload)).json()
        print(f"   criteria: {[x['name'] for x in crit['criteria']]}")
        print(f"   hidden_factor: {crit['hidden_factor']['name'] if crit['hidden_factor'] else None}")
        print(f"   gut: {gut['gut_route']} — {gut['reason'][:60]}")

        # 3) deterministic score (use real criteria ids, example allocation)
        print("\n3) DETERMINISTIC SCORE")
        cids = [x["id"] or x["name"].lower() for x in crit["criteria"]]
        rids = [r["id"] for r in hero["routes"]]
        weights = {cid: round(100 / len(cids), 2) for cid in cids}
        scores = {
            cid: {rid: (55 if (i % len(rids)) == j else 15)
                  for j, rid in enumerate(rids)}
            for i, cid in enumerate(cids)
        }
        rep = (await c.post(f"{BASE}/api/score",
                            json={"routes": rids, "weights": weights, "scores": scores})).json()
        print(f"   winner={rep['winner']}  ranking={rep['ranking']}")
        print(f"   dominant={rep['dominant_factor']['criterion']}  flip={rep['flip']}")

        # 4) assumption + premortem
        print("\n4) ASSUMPTION + PRE-MORTEM")
        f = rep["flip"]
        name = {x["id"] or x["name"].lower(): x["name"] for x in crit["criteria"]}
        label = {r["id"]: r["label"] for r in hero["routes"]}
        asmp = (await c.post(f"{BASE}/api/assumption", json={
            "feasible": f["feasible"],
            "from_name": name.get(f["from_criterion"], f["from_criterion"]),
            "to_name": name.get(f["to_criterion"], f["to_criterion"]),
            "delta": f["delta"],
            "winner_label": label.get(rep["winner"], rep["winner"]),
            "challenger_label": label.get(f["challenger"], f["challenger"]),
        })).json()
        win = next(r for r in hero["routes"] if r["id"] == rep["winner"])
        prem = (await c.post(f"{BASE}/api/premortem", json={
            "decision": hero["decision"],
            "route_label": win["label"],
            "route_desc": win["description"],
        })).json()
        print(f"   assumption: {asmp['assumption'][:100]}")
        print(f"   failure_modes: {len(prem['failure_modes'])}")
        for fm in prem["failure_modes"]:
            print(f"     - {fm['reason'][:70]}")

        # 5) journal
        print("\n5) JOURNAL")
        j = (await c.post(f"{BASE}/api/journal", json={
            "decision": hero["decision"], "criteria": crit["criteria"],
            "weights": weights, "scores": scores, "winner": rep["winner"],
            "assumption": asmp["assumption"], "gut_route": gut["gut_route"],
            "next_step": "verify the assumption",
        })).json()
        print(f"   saved id={j['id']} revisit_at={j['revisit_at'][:10]}")
        print("\n✓ FULL REAL-MODEL PIPELINE OK")


asyncio.run(main())
