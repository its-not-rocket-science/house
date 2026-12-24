#!/usr/bin/env python3
"""add_factors.py - adds two ranking factors to EVERY scorecard (idempotent, run from repo root):
  * "Garden size"                 (cat Space)     weight x1.5 - bigger is better
  * "London move (2 households)"  (cat Logistics) weight x2   - how easy it is to move two households from London
Garden: scored 0-3 from acres / dimensions / wording in the listing text. Unknown size = 1 (unresolved).
   3 = >=0.5 acre or 'large/extensive' garden/grounds   2 = decent/generous/~0.2+ acre/long garden
   1 = small, courtyard, low-maintenance or size not stated   0 = no garden
London: from journeys.london_car_mins (else estimated from straight-line distance to central London).
   <=100 min = 3, <=150 = 2, <=210 = 1, longer = 0.  Rail time is quoted in the note (family without cars / helpers).
Weights live in scripts/priorities.py. Notes beginning 'AUTO' are rewritten each run; edit scores via the site's scorecard overrides.
Then run: python scripts/rescore_priorities.py"""
import json, math, re, sys
from pathlib import Path
sys.path.insert(0, "scripts")
import priorities as pr
D = Path("data")
props = json.loads((D/"properties.json").read_text(encoding="utf-8"))
sc = json.loads((D/"scorecards.json").read_text(encoding="utf-8"))
LON = (51.5074, -0.1278)

def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 2*6371*math.asin(math.sqrt(h))

def garden(p):
    t = " ".join(str(p.get(k, "")) for k in ("full_desc", "short_desc", "name", "caveat")).lower()
    t = t.replace("\u2019", "'")
    if re.search(r"\bno (?:private |rear |front )?(?:garden|outside space)\b", t): return 0, "No garden stated", True
    t_ac = re.sub(r"[^.]*(?:separately|alongside|available to buy)[^.]*\.?", " ", t)   # land sold separately doesn't count
    ac = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*(?:acres?|ac\b)", t_ac)]
    # ignore land sold SEPARATELY
    if ac:
        a = max(ac)
        return (3 if a >= 0.5 else 2 if a >= 0.2 else 2), f"AUTO: ~{a:g} acre(s) mentioned in listing", True
    ft = [int(x) for x in re.findall(r"(\d{2,3})\s*(?:ft|foot|')\s*(?:long\s+)?(?:rear\s+)?(?:garden|plot)", t)]
    ft += [int(x) for x in re.findall(r"garden[^.]{0,40}?(\d{2,3})\s*(?:ft|foot|')", t)]
    if ft:
        f = max(ft); return (3 if f >= 90 else 2 if f >= 50 else 1), f"AUTO: garden ~{f}ft long (listing)", True
    if re.search(r"large|extensive|substantial|wraparound|wrap-around|wrap around|spacious garden|grounds|paddock|orchard|generous (?:rear |front |private )?(?:garden|plot|grounds)|mature garden", t) and "garden" in t or re.search(r"(?:large|extensive|substantial|generous|huge)\s+(?:\w+\s+){0,2}(?:garden|plot|grounds|land)", t):
        return 3 if re.search(r"extensive|substantial|grounds|paddock|orchard|huge|wraparound|wrap-around", t) else 2, "AUTO: described as large/generous (no size given)", True
    if re.search(r"courtyard|low[- ]maintenance|compact|small (?:\w+ )?garden|patio garden|enclosed (?:rear )?garden|terrace garden|artificial lawn", t):
        return 1, "AUTO: small / low-maintenance garden", True
    if "garden" in t or "outside space" in t or "grounds" in t:
        return 1, "AUTO: garden mentioned but size not stated - ask agent (m2/sq ft)", False
    return 0, "AUTO: no garden mentioned in listing - check", False

def london(p):
    j = p.get("journeys") or {}
    car, rail = j.get("london_car_mins"), j.get("london_rail_mins")
    est = False
    if not car and p.get("lat") and p.get("lng"):
        car, est = round(34.8 + 0.623*km((p["lat"], p["lng"]), LON)), True
    if not car: return 1, "AUTO: no journey data", False
    s = 3 if car <= 100 else 2 if car <= 150 else 1 if car <= 210 else 0
    n = f"AUTO: ~{car} min by car{' (estimated from distance)' if est else ''}"
    if rail: n += f", ~{rail} min by rail"
    return s, n + " from London - removals van + family cars/trains for two households", not est

n = 0
for p in props:
    c = sc.get(str(p["ref"]))
    if not c: continue
    for cat, label, fn in (("Space", pr.GARDEN_LABEL, garden), ("Logistics", pr.LONDON_LABEL, london)):
        s, note, res = fn(p)
        item = {"cat": cat, "label": label, "score": s, "note": note, "resolved": res}
        for i, old in enumerate(c["scores"]):
            if old["label"] == label:
                c["scores"][i] = item; break
        else:
            c["scores"].append(item); n += 1
    c["overall_pct"] = pr.wpct(c["scores"])
(D/"scorecards.json").write_text(json.dumps(sc, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Added {n} new items; scores refreshed for {len(sc)} scorecards. Now run: python scripts/rescore_priorities.py")
