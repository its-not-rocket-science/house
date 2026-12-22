#!/usr/bin/env python3
"""apply_dec22_updates.py - agent replies received 22 Dec 2026. Run from repo root AFTER git pull
(idempotent):  python scripts/apply_dec22_updates.py   then   python scripts/rescore_priorities.py
  * Waterloo Farmhouse, Chew Magna (94600977) - Nancekivell reply (barns separate, coal Rayburn, septic)
  * Blossom Cottage, Milborne Port (166782104)  - withdrawn from market -> not proceeding
  * Lon Bedwen, Sketty (92086398)               - Yopa agent contact details"""
import json, sys
from pathlib import Path
sys.path.insert(0, "scripts")
D = Path("data"); TODAY = "22/12/2026"
def load(n): return json.loads((D/n).read_text(encoding="utf-8"))
def save(n, o): (D/n).write_text(json.dumps(o, indent=2, ensure_ascii=False), encoding="utf-8")
props, sc, notes = load("properties.json"), load("scorecards.json"), load("notes.json")
P = {str(p["ref"]): p for p in props}
def setn(ref, text, marker):
    cur = notes["notes"].get(ref) or {}
    t = cur.get("text", "")
    if marker not in t:
        t = (t + "\n\n" if t else "") + text
    notes["notes"][ref] = {**cur, "date": TODAY, "text": t}
def agent(ref, status=None, email=None, phone=None):
    if status:
        notes.setdefault("agentStatus", {})[ref] = status
        notes.setdefault("agentStatusDate", {})[ref] = TODAY
    if email: notes.setdefault("agentEmail", {})[ref] = email
    if phone: notes.setdefault("agentPhone", {})[ref] = phone
def score(ref, label, val, note, resolved=True, cat=None):
    for s in sc[ref]["scores"]:
        if s["label"] == label and (cat is None or s["cat"] == cat):
            s["score"], s["note"], s["resolved"] = val, note, resolved
def pct(ref):
    try:
        import priorities; sc[ref]["overall_pct"] = priorities.wpct(sc[ref]["scores"])
    except Exception as e: print("  (overall_pct left for rescore_priorities.py)", e)

# ---- 1. Waterloo Farmhouse, Chew Magna
r = "94600977"
if r in P:
    p = P[r]
    p["price_display"] = "Guide £425,000 (house only; barns + 2 acres separate £250k = £675k whole)"
    p["caveat"] = ("barns + 2 acres NOT included (separate £250k; whole £675k); coal Rayburn + night storage heaters "
                   "(no gas/oil); septic tank; needs modernisation; rights of way")
    p["short_desc"] = p["short_desc"].replace("available to buy alongside", "available separately (guide £250,000)") \
        .replace("For sale at auction (£2k buyer contribution on completion).",
                 "Failed to reach reserve at auction; now offered for sale (legal pack/contract available to sign).")
    agent(r, "replied", "chloe@nancekivellandpartners.co.uk", "07475 031835")
    setn(r, "AGENT REPLY (22/12/2026)\nChloe Brown BSc(Hons), Nancekivell & Partners Ltd, Rural Chartered Surveyors "
            "(07475 031835 | chloe@nancekivellandpartners.co.uk)\n"
            "- Sale method: did NOT reach reserve at auction; now offered for sale. Legal pack and contract available to view and sign.\n"
            "- Stone barns + 2 acres available SEPARATELY, guide £250,000 -> whole £675,000 (over budget). House alone £425,000.\n"
            "- Barns: potential, subject to planning permission (no detail on planning history given).\n"
            "- Heating: coal Rayburn + night storage heaters. No oil or gas at the property.\n"
            "- Drainage: septic tank.\n- Flooding: agent not aware of any.\n"
            "Not answered: viewing/video, boiler age & running costs, planning history, whether the £2k auction contribution still applies.",
         "AGENT REPLY (22/12/2026)")
    score(r, "Independent entrance", 0, "Barns are a separate £250k purchase (whole £675k) - not available as an annexe within budget.", cat="Annexe")
    score(r, "Planning / building control", 0, "Barn conversion subject to planning; agent gave no history. Only relevant if barns bought separately (£250k).", cat="Annexe")
    score(r, "Fuel type", 0, "Coal Rayburn + night storage heaters; no oil or gas (agent 22/12). Solid-fuel/electric - replace cost.", cat="Heating")
    score(r, "Heating fuel / system", 0, "Coal Rayburn + night storage heaters (agent 22/12). Heat-pump/solar upgrade needed.", cat="Energy")
    score(r, "Drainage type", 1, "Septic tank (agent 22/12) - check compliance with binding rules / age / soakaway.", cat="Drainage")
    score(r, "Flood risk", 2, "Agent not aware of any flooding (22/12). Chew Valley can flood - still check EA map for BS41 postcode.", cat="Risk")
    score(r, "Budget headroom", 2, "House £425k guide (£55k under budget); now not at auction. Barns/land extra £250k.", cat="Transaction")
    s = sc[r]
    answered = ("sale method", "heating and drainage", "sold with the house or separately")
    s["questions"] = [q for q in s["questions"] if not any(a in q.lower() for a in answered)]
    for q in ("Since it failed to reach reserve, is the £425k guide negotiable and has any offer been made?",
              "Is the £2k buyer contribution still payable now it is a private sale?",
              "Septic tank: age, last emptying, compliant with 2020 binding rules? Is it shared or does it discharge to a watercourse?",
              "Coal Rayburn + night storage: annual running costs and condition of the Rayburn and flue? Is the 5th (second-floor) bedroom heated?",
              "Barns/2 acres: any planning history or pre-app? Would the vendor sell house first with an option on the barns?"):
        if q not in s["questions"]: s["questions"].append(q)
    s["red_flags"] = [f for f in s["red_flags"] if not f.startswith(("Auction sale","Farmhouse likely oil"))]
    for f in ("Barns + 2 acres sold separately (£250k) - whole £675k is over budget",
              "Heating: coal Rayburn + night storage heaters only - full heating replacement likely"):
        if f not in s["red_flags"]: s["red_flags"].append(f)
    pct(r)

# ---- 2. Blossom Cottage withdrawn
r = "166782104"
if r in P:
    P[r]["status"] = "not-proceeding"
    notes.setdefault("statusOverrides", {})[r] = "not-proceeding"
    agent(r, "not-proceeding")
    setn(r, "AGENT REPLY (22/12/2026)\nMica Scholan, Sherborne Office: after speaking with the vendor, the property has been "
            "taken OFF THE MARKET. Offered to arrange viewings of other properties.", "taken OFF THE MARKET")
    print("Blossom Cottage -> not proceeding")

# ---- 3. Lon Bedwen, Sketty - Yopa
r = "92086398"
if r in P:
    agent(r, "contacted", "callum.davies@yopa.co.uk", "07796 635718")
    setn(r, "AGENT DETAILS (16/12/2026)\nYopa passed on the agent's details (Julie Huskisson, Yopa): Callum Davies, "
            "07796 635718 | callum.davies@yopa.co.uk. Julie says to ask him any questions about the property. "
            "ACTION: send questions to Callum.", "Callum Davies")

save("properties.json", props); save("scorecards.json", sc); save("notes.json", notes)
print("Done. Now run: python scripts/rescore_priorities.py")
