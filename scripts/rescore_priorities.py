#!/usr/bin/env python3
"""rescore_priorities.py — apply the Dec 2026 priorities (run from repo root; idempotent).
  * adds 'Downstairs toilet' (weight x3, a MUST — confirmed absent = -25 rank penalty)
  * adds 'Indoor smoking space' (non-bedroom indoor room Mum can smoke in; weight x2)
  * annexe + smoke-separation items weigh x0.35 (see priorities.py)
  * recomputes overall_pct (weighted) and re-ranks (same caveat penalty / chain bonus as update_broadband.py)
Scores come from listing text; anything not evidenced is score 1 (toilet) / 2 (smoking), unresolved, and a question is added.
Edit EXPLICIT below to override."""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from priorities import wpct, req_penalty
DATA = Path("data")
L = lambda f: json.loads((DATA/f).read_text(encoding="utf-8"))
P, S, N = L("properties.json"), L("scorecards.json"), L("notes.json")
PM = {p["ref"]: p for p in P}
OWN = ("Downstairs toilet", "Indoor smoking space")
# notes this script writes itself — anything else on those rows is a human/agent answer and is kept
AUTO = ("Downstairs WC/cloakroom/ground-floor", "Single-storey", "Downstairs toilet not stated",
        "Two or more living", "A second living space", "Reception layout not stated", "Annexe living space")

# ref -> (toilet_score, toilet_note, toilet_resolved, smoke_score, smoke_note, smoke_resolved)
EXPLICIT = {
 "94186755": (3,"Push-button WC in ground-floor bathroom + first-floor cloakroom (listing)",True, 3,"Two receptions (lounge + dining) — one can be the smoking room",True),
 "94190244": (3,"Downstairs WC (listing)",True, 3,"Lounge/dining 29ft + separate dining room",True),
 "94722246": (2,"Ground-floor bathroom (WC presumed) — confirm",False, 3,"Playroom/study reception + living room + kitchen/dining",True),
 "171155804":(3,"Ground-floor wet room with WC (listing)",True, 3,"Lounge, family room, conservatory off kitchen/diner",True),
 "91948023": (3,"Separate WC listed in the room schedule (bungalow)",True, 2,"One lounge/diner; spare bedroom could become a second room",False),
 "168742082":(3,"Downstairs WC (listing)",True, 3,"Two receptions + large utility + integral garage",True),
 "92608863": (3,"Cloakroom (listing)",True, 3,"Lounge + open-plan family room",True),
 "165393242":(1,"All bedrooms upstairs; downstairs toilet not stated — utility/porch may have one — ask",False, 3,"Living room + large kitchen/dining + conservatory",True),
 "93331203": (3,"Ground-floor shower room (WC presumed) — confirm",False, 3,"Three reception rooms + garden office/games outbuilding",True),
 "93258531": (3,"Bungalow with bathrooms/en-suites on the one floor",True, 3,"Annexe lounge with French doors + main house rooms",True),
 "95640741": (3,"Downstairs toilet on the ground floor (listing)",True, 3,"Living room, dining room and separate study",True),
 "145880918":(3,"Ground-floor bath (WC presumed) — confirm",False, None,None,None),
}
WC = re.compile(r"downstairs (wc|w\.c|toilet|cloak|shower|bathroom)|cloakroom|ground[- ]floor (wc|w\.c|toilet|shower|bathroom|wet|cloak)|(wc|toilet|cloakroom) (on the )?(ground|downstairs)|guest (wc|cloak)|wet[- ]?room|(shower|bath)room.{0,25}ground|ground.{0,25}(shower|bath)room|separate wc|\bwc\b.{0,10}(utility|hall|porch)", re.I)
BUNG = re.compile(r"bungalow|single[- ]storey|chalet bungalow|level (access|throughout)", re.I)
CONS = re.compile(r"conservator|sun ?room|garden room|orangery|summer ?house|games room|playroom|snug|study|family room|boot ?room|reception", re.I)
NREC = re.compile(r"(\d|two|three|four|five|2|3|4)[- ]+(?:versatile |separate |further |good[- ]sized |large )?(reception|living)", re.I)
W2N = {"two":2,"three":3,"four":4,"five":5}

def text(ref):
    p = PM[ref]; sc = S.get(ref, {})
    return " ".join(str(x or "") for x in (p.get("name"), p.get("short_desc"), p.get("full_desc"), p.get("caveat"), p.get("annexe_notes"))) + " " + " ".join(s.get("note","") for s in sc.get("scores", []) if s.get("label") not in OWN)

def judge(ref):
    t = text(ref); p = PM[ref]
    # toilet
    if ref in EXPLICIT and EXPLICIT[ref][0] is not None: tw = EXPLICIT[ref][:3]
    elif WC.search(t): tw = (3, "Downstairs WC/cloakroom/ground-floor shower room indicated in listing text", True)
    elif BUNG.search(t) or p.get("caveat") == "bungalow": tw = (3, "Single-storey — toilet on the ground floor (presumed; confirm)", False)
    else: tw = (1, "Downstairs toilet not stated — ASK the agent (must-have)", False)
    # smoking space
    if ref in EXPLICIT and EXPLICIT[ref][3] is not None: sm = EXPLICIT[ref][3:]
    else:
        n = 0
        m = NREC.search(t)
        if m:
            g = m.group(1).lower(); n = W2N.get(g, int(g) if g.isdigit() else 0)
        annexe = p.get("annexe") in ("yes", "confirmed")
        if annexe: sm = (3, "Annexe living space (or a main-house reception) can serve as Mum's smoking room — check smoke separation", False)
        elif n >= 2 or len(CONS.findall(t)) >= 2: sm = (3, "Two or more living/reception spaces indicated — one can be designated for smoking", True)
        elif CONS.search(t): sm = (2, "A second living space appears to exist — confirm it is separate from the bedrooms", False)
        else: sm = (2, "Reception layout not stated — a 5-bed house normally has a second room; confirm", False)
    return tw, sm

def put(sc, label, cat, score, note, resolved):
    for s in sc["scores"]:
        if s["label"] == label: s.update(score=score, note=note, resolved=resolved); return
    sc["scores"].append({"cat": cat, "label": label, "score": score, "note": note, "resolved": resolved})

stats = {"wc3":0,"wc1":0,"wc0":0,"sm3":0,"sm2":0}
for ref, sc in S.items():
    if ref not in PM: continue
    (ts, tn, tr), (ss, sn, sr) = judge(ref)
    prior = next((s for s in sc["scores"] if s["label"] == "Downstairs toilet"), None)
    if prior and ref not in EXPLICIT and not prior["note"].startswith(AUTO):
        ts, tn, tr = prior["score"], prior["note"], prior.get("resolved", True)      # keep a human/agent answer
    priorS = next((s for s in sc["scores"] if s["label"] == "Indoor smoking space"), None)
    if priorS and ref not in EXPLICIT and not priorS["note"].startswith(AUTO):
        ss, sn, sr = priorS["score"], priorS["note"], priorS.get("resolved", True)
    put(sc, "Downstairs toilet", "Mobility", ts, tn, tr)
    put(sc, "Indoor smoking space", "Smoking", ss, sn, sr)
    sc.setdefault("questions", [])
    q = "Is there a downstairs toilet (WC/cloakroom)? Where is it, and could a ground-floor shower be added?"
    if ts < 3 and q not in sc["questions"]: sc["questions"].append(q)
    q2 = "Besides the bedrooms, is there a separate room (second reception, conservatory, outbuilding) where a smoker could smoke indoors?"
    if ss < 3 and q2 not in sc["questions"]: sc["questions"].append(q2)
    sc["overall_pct"] = wpct(sc["scores"]); PM[ref]["overall_pct"] = sc["overall_pct"]
    stats["wc3" if ts == 3 else "wc1" if ts else "wc0"] += 1; stats["sm3" if ss == 3 else "sm2"] += 1

PEN = {"flood":-15,"flood-check":-8,"ferry":-20,"prc":-12,"logistics":0,"duplicate":-50,"bungalow":-5,"knotweed":-10,"project":-15}
BON = {"no_chain":10,"chain_breaker":8,"park_home":8,"new_build":3,"chain":0,"unknown":0}
cs = N.get("chainStatus", {})
old = {p["ref"]: p["rank"] for p in P}
key = lambda p: S.get(p["ref"], {}).get("overall_pct", 0) + PEN.get(p.get("caveat"), 0) + req_penalty(S.get(p["ref"], {}).get("scores", [])) + BON.get(cs.get(p["ref"], "unknown"), 0)
for i, p in enumerate(sorted(P, key=key, reverse=True), 1): p["rank"] = i
for f, o in (("properties.json", P), ("scorecards.json", S)):
    (DATA/f).write_text(json.dumps(o, indent=2, ensure_ascii=False), encoding="utf-8")
AC = DATA/"agent_calls.json"
if AC.exists():
    A = json.loads(AC.read_text(encoding="utf-8"))
    for a in A:
        if a["ref"] in PM: a["rank"] = PM[a["ref"]]["rank"]
    AC.write_text(json.dumps(A, indent=2, ensure_ascii=False), encoding="utf-8")
print("toilet: confirmed/likely", stats["wc3"], "| unknown", stats["wc1"], "| smoking space 3:", stats["sm3"], " 2:", stats["sm2"])
print("Top 15 now:")
for p in sorted(P, key=lambda p: p["rank"])[:15]:
    print(f"  #{p['rank']:>2} (was {old[p['ref']]:>2}) {p['overall_pct']}%  {p['name'][:58]}")
print("Biggest risers/fallers:")
d = sorted(P, key=lambda p: old[p["ref"]] - p["rank"])
for p in d[:4] + d[-4:]: print(f"  {old[p['ref']]:>2}->{p['rank']:>2}  {p['name'][:55]}")
