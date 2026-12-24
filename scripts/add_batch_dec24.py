#!/usr/bin/env python3
"""add_batch_dec24.py - add Cartier Close, Yeovil (92079228) + Sunnyside Road, Wyke Regis (93561978). Run from repo root after git pull. Self-contained, idempotent.
Then run: python scripts/add_factors.py ; python scripts/rescore_priorities.py"""
# ---- helpers (inlined from add_batch_dec16.py so this script is self-contained) ----
#!/usr/bin/env python3
"""
add_batch_dec16.py — add 5 listings (Brighton, Pontarddulais, Llannon, Llanelli, Poole) (batch of 16 Dec 2026)

Run from the repo root, AFTER `git pull`:
    python add_batch_dec16.py

Safe to re-run: anything already present (by Rightmove ref, or listed in any
existing property's duplicate_refs) is skipped. Only ADDS entries — it never
changes or overwrites existing properties or scorecards.

Adds, per property:
  - data/properties.json   one entry (status 'active')
  - data/scorecards.json   the 14 standard items + questions + red flags
                           (Energy / Neighbourhood items are deliberately NOT
                           added — energy_assessment.py and
                           neighbourhood_quality.py add those themselves)
  - data/notes.json        chainStatus 'no_chain' for both no-chain listings (drives the pill + rank bonus)

Postcodes are representative street-level postcodes (Rightmove does not publish
the full postcode). lat/lng are approximate (coords_approx: true).
"""
import json
import sys
from pathlib import Path

DATA = Path("data")
PROPS_F, SC_F, NOTES_F = DATA / "properties.json", DATA / "scorecards.json", DATA / "notes.json"

if not PROPS_F.exists():
    print("ERROR: run from the repo root (data/properties.json not found)")
    sys.exit(1)


def contact(ref):
    return ("https://www.rightmove.co.uk/property-for-sale/contactBranch.html"
            f"?backToPropertyURL=%2Fproperties%2F{ref}&propertyId={ref}")


def energy(epc="unknown", src="not stated", fuel="unknown", note=""):
    return {"epc": epc, "epc_source": src, "fuel": fuel,
            "solar_viability": "unknown", "solar_cost_est": 0, "solar_notes": "",
            "ashp_viability": "unknown", "ashp_cost_est": 0,
            "ashp_bus_eligible": False, "ashp_net_cost_est": 0,
            "energy_notes": note}


# ---------------------------------------------------------------------------
# Properties
# ---------------------------------------------------------------------------
STD_ANNEXE_NONE = lambda note, plan: [
    ("Annexe", "Independent entrance", 0, note, True),
    ("Annexe", "Shower / wetroom", 0, "No annexe", True),
    ("Annexe", "Kitchen/kitchenette", 0, "No annexe", True),
    ("Annexe", "Planning / building control", 0, plan, False),
]


def card(ref, annexe_items, bed, shower, fuel, drain, flood, chain, budget, play,
         questions, red_flags, listed_note="No mention of listed status in listing"):
    R = lambda t, d: (t[0], t[1], t[2] if len(t) > 2 else d)
    items = annexe_items + [
        ("Mobility", "Ground floor bedroom", *R(bed, True)),
        ("Mobility", "Walk-in shower / wetroom", *R(shower, True)),
        fuel,
        ("Drainage", "Drainage type", *R(drain, False)),
        ("Connectivity", "Broadband", 2, "Not yet checked — update_broadband.py scores this from Ofcom data", False),
        ("Risk", "Flood risk", *R(flood, False)),
        ("Risk", "Listed building", 3, listed_note, False),
        ("Transaction", "Chain", *R(chain, True)),
        ("Transaction", "Budget headroom", *R(budget, True)),
        ("Space", "Play room", *R(play, True)),
    ]
    scores = [{"cat": c, "label": l, "score": s, "note": n, "resolved": r} for c, l, s, n, r in items]
    return {"ref": ref, "overall_pct": round(sum(s["score"] for s in scores) / (len(scores) * 3) * 100),
            "scores": scores, "questions": questions, "red_flags": red_flags}




NEW_PROPS = [
 {"ref":"92079228","name":"Cartier Close, Yeovil — 5-bed Det (2019), 4 Baths, Double Garage, EV Charger","price":425000,"price_display":"Offers over £425,000 (reduced 9 Dec 2026)",
  "location":"Cartier Close, Yeovil, Somerset, BA21","cluster":"Somerset West","agent":"Evolve Estate Agents, Yeovil — 01935 313359","annexe":"no",
  "caveat":"no annexe; modern 2019 build; downstairs cloakroom WC but no ground-floor bedroom/shower stated; double garage + EV charger; £55k under budget; EPC, heating, chain, flood, garden size not stated",
  "short_desc":"Detached five-bedroom, four-bathroom house built in 2019 over three floors, in a cul-de-sac in Yeovil. Two reception rooms, utility room, downstairs cloakroom with WC, tiered landscaped rear garden with lawn and patio, double garage, driveway for two cars and an EV charger. Bedroom four has skylights. Freehold; size not stated. Reduced 9 Dec 2026. Agent ref EVOL_006584; one floorplan, 31 photos.",
  "lat":50.9520,"lng":-2.6150,"postcode":"BA21","energy":energy("unknown","not stated","unknown","2019 build - EPC likely B/C but not shown; heating not stated.")},
 {"ref":"93561978","name":"Sunnyside Road, Wyke Regis — 5-bed Semi, Sea Views, No Chain, Workshop + Garden Room","price":425000,"price_display":"Offers over £425,000 (reduced 23 Nov 2026)",
  "location":"Sunnyside Road, Wyke Regis, Weymouth, Dorset, DT4","cluster":"West Dorset","agent":"Beaumont Jones Estate Agents, Weymouth — 01305 235823","annexe":"no",
  "caveat":"no annexe; semi over three floors; downstairs WC but no ground-floor bedroom/shower stated; no chain; sea views; garden room + powered workshop; £55k under budget; EPC/heating/flood/garden size not stated; coastal - check flood and landslip",
  "short_desc":"Semi-detached freehold house over three floors with panoramic sea views and no onward chain. Four/five double bedrooms, two reception rooms, first-floor en-suite shower room, family bathroom and a separate downstairs WC. Rear garden with patio, raised beds and artificial lawn; garden room and a powered workshop with adjoining sun room; off-road parking for two cars. Council tax band D. Reduced 23 Nov 2026. One floorplan.",
  "lat":50.5985,"lng":-2.4790,"postcode":"DT4","energy":energy("unknown","not stated","unknown","EPC and heating not stated; mains gas and electric listed.")}
]
for p in NEW_PROPS:
    p.update({"rightmove_url":f"https://www.rightmove.co.uk/properties/{p['ref']}","contact_url":contact(p["ref"]),"status":"active","duplicate_refs":[],"coords_approx":True,"overall_pct":0})

NEW_CARDS = {
 "92079228": card("92079228", STD_ANNEXE_NONE("No annexe; double garage only","No annexe"),
   (0,"No ground-floor bedroom stated - three floors, 5 bedrooms upstairs",False),(0,"No ground-floor shower stated - cloakroom WC only",False),
   ("Heating","Fuel type",1,"Heating not stated - 2019 build, likely gas boiler; confirm",False),(3,"2019 estate - mains drainage",False),
   (2,"Flood risk not stated - check EA map for BA21",False),(1,"Chain not stated",False),(3,"£55k under budget at offers over £425k",True),(2,"Two receptions + utility; no dedicated playroom",True),
   ["Any onward chain? Reason for sale and why reduced on 9 Dec?","Heating fuel, boiler age, EPC rating and running costs?","Is the ground-floor study/second reception usable as a bedroom with a shower room added?","Garden size (sq ft/m) and aspect? Is the tiered garden steep?","Remaining NHBC/builder warranty? Any estate management fee?","Council tax band and broadband speeds?","Smoking: is there a ground-floor room (not a bedroom) mum could smoke in?"],
   ["No ground-floor bedroom or shower","EPC/heating/chain unstated","Tiered garden - check steps for mobility"]),
 "93561978": card("93561978", STD_ANNEXE_NONE("No annexe; garden room + powered workshop in the garden (not residential)","No annexe"),
   (0,"No ground-floor bedroom stated - three floors, bedrooms above",False),(0,"No ground-floor shower - en-suite is first floor; separate downstairs WC only",True),
   ("Heating","Fuel type",1,"Mains gas listed; heating system not stated",False),(3,"Mains drainage listed",True),
   (1,"Flood risk not stated - Wyke Regis is coastal; check EA map and landslip (Portland/Weymouth coast)",False),(3,"No onward chain (listing)",True),(3,"£55k under budget at offers over £425k",True),(2,"Two receptions; garden room and workshop for hobbies/play",True),
   ["EPC rating, heating type, boiler age?","Garden size and is it level? Garden room and workshop: planning/building regs, power supply, insulated?","Could a ground-floor reception become a bedroom with a shower room added?","Why reduced 23 Nov? Any offers?","Landslip/coastal erosion or flood history? Sea-view side exposure to storms?","Smoking: is there a ground-floor non-bedroom room (e.g. sun room) mum could use?","Broadband speeds and council tax confirmation (band D)?"],
   ["No ground-floor bedroom or shower","Coastal: flood/landslip to check","EPC and heating unstated"])
}
NO_CHAIN = {"93561978"}
props=json.loads((DATA/"properties.json").read_text(encoding="utf-8"))
sc=json.loads((DATA/"scorecards.json").read_text(encoding="utf-8"))
notes=json.loads((DATA/"notes.json").read_text(encoding="utf-8"))
have={str(p["ref"]) for p in props}|{str(d) for p in props for d in p.get("duplicate_refs",[])}
nr=max(p.get("rank",0) for p in props)+1; n=0
for p in NEW_PROPS:
    if p["ref"] in have: print("  SKIP",p["ref"]); continue
    c=NEW_CARDS[p["ref"]]; p["rank"]=nr; nr+=1; p["overall_pct"]=c["overall_pct"]
    props.append(p); sc.setdefault(p["ref"],c)
    if p["ref"] in NO_CHAIN: notes.setdefault("chainStatus",{}).setdefault(p["ref"],"no_chain")
    n+=1; print("  ADD",p["ref"],p["name"],c["overall_pct"],"%")
if n:
    (DATA/"properties.json").write_text(json.dumps(props,indent=2,ensure_ascii=False),encoding="utf-8")
    (DATA/"scorecards.json").write_text(json.dumps(sc,indent=2,ensure_ascii=False),encoding="utf-8")
    (DATA/"notes.json").write_text(json.dumps(notes,indent=2,ensure_ascii=False),encoding="utf-8")
print(f"Added {n}. Total {len(props)}. Next: python scripts/rescore_priorities.py")
