#!/usr/bin/env python3
"""fix_ivy_cross.py - Ivy Cross (92724852) has NO annexe (floorplan confirms).
Run from repo root AFTER git pull:  python scripts/fix_ivy_cross.py
Idempotent. Fixes properties.json, scorecards.json, notes.json, photo categories."""
import json, re
from pathlib import Path
REF = "92724852"
D = Path("data")
def load(n): return json.loads((D/n).read_text(encoding="utf-8"))
def save(n, o): (D/n).write_text(json.dumps(o, indent=2, ensure_ascii=False), encoding="utf-8")

props = load("properties.json")
for p in props:
    if str(p["ref"]) == REF:
        p["annexe"] = "none"
        for k in ("short_desc", "caveat", "name"):
            if isinstance(p.get(k), str):
                p[k] = re.sub(r"\b(confirmed|potential)\s+annexe\b", "no annexe", p[k], flags=re.I)
        print("properties.json: annexe -> none")
save("properties.json", props)

sc = load("scorecards.json")
if REF in sc:
    for s in sc[REF]["scores"]:
        if s["cat"] == "Annexe":
            s["score"] = 0; s["resolved"] = True
            s["note"] = "No annexe - floorplan shows none (house only; porch store/utility/store room are not self-contained)."
    try:
        import sys; sys.path.insert(0, "scripts"); import priorities
        sc[REF]["overall_pct"] = priorities.wpct(sc[REF]["scores"])
    except Exception as e:
        print("  (overall_pct not recomputed - run rescore_priorities.py):", e)
    qs = sc[REF].get("questions") or []
    sc[REF]["questions"] = [q for q in qs if "annexe" not in q.lower()]
    print("scorecards.json: annexe items zeroed/resolved")
save("scorecards.json", sc)

n = load("notes.json")
txt = n.setdefault("notes", {}).setdefault(REF, {})
t = txt.get("text", "")
t = "\n".join(l for l in t.split("\n")
              if not re.search(r"annexe.*(confirm|detail)|(confirm|detail).*annexe", l, re.I)
              or "CORRECTION" in l)
if "CORRECTION (annexe)" not in t:
    t += ("\n\nCORRECTION (annexe) 20/12/2026: There is NO annexe. Earlier annexe confirmation was due to "
          "photos wrongly categorised as annexe; the floorplan shows the house only. Mum would share the main "
          "house (ground-floor bedroom + walk-in shower room).")
txt["text"] = t.strip()
for key in ("photoSections",):
    if REF in n.get(key, {}):
        del n[key][REF]; print("notes.json: photo categories cleared (all photos = one flat gallery)")
for key in ("questionAnswers", "checkedQuestions"):
    d = n.get(key, {}).get(REF)
    if isinstance(d, dict):
        for k in [k for k, v in d.items() if "annexe" in str(k).lower() or "annexe" in str(v).lower()]:
            d.pop(k)
save("notes.json", n)
print("Done. Now run: python scripts/rescore_priorities.py  then commit/push.")
