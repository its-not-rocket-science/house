#!/usr/bin/env python3
"""add_batch_dec19.py — add 6 Sussex-coast listings (19 Dec 2026; Selsey added 19 Dec evening). Run from repo root. Self-contained.
Idempotent. Adds property + 14 standard scorecard items (+ chainStatus). Then run rescore_priorities.py."""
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



# ---- batch ----
DATA = Path("data")

NEW_PROPS = [
 {"ref":"94186755","name":"Arundel Road, Worthing — 5-bed Det Chalet, Ground-Floor Bed + Bathroom","price":450000,"price_display":"Guide £450,000",
  "location":"Arundel Road, Worthing, West Sussex, BN13","cluster":"West Sussex","agent":"Bacon & Company, Broadwater — 01903 524000","annexe":"no",
  "caveat":"no annexe; chalet — ground-floor 'bedroom three/office' + ground-floor bathroom (step-in shower, WC) + first-floor cloakroom; EPC D; fuel/chain/flood not stated; £30k under budget; far from other clusters",
  "short_desc":"Detached chalet, five bedrooms (one ground-floor room labelled bedroom three/office), 1,464 sq ft. Two receptions (lounge and open-plan dining room), fitted kitchen, ground-floor bathroom with step-in shower cubicle and push-button WC, plus a first-floor cloakroom. Block-paved driveway for four to five cars, side garden with shed. Double glazed, wall-mounted boiler and radiators (fuel not stated), EPC D, council tax band F. Guide £450,000.",
  "lat":50.8300,"lng":-0.4120,"postcode":"BN13","energy":energy("D","listing","unknown","EPC D; boiler fuel not stated.")},
 {"ref":"94190244","name":"Old Shoreham Road, Lancing — 5-bed Semi, Chain Free, Double Garage","price":475000,"price_display":"£475,000 (reduced 3 Nov 2026)",
  "location":"Old Shoreham Road, Lancing, West Sussex, BN15 0QZ","cluster":"West Sussex","agent":"Jacobs Steel, Lancing — 01903 497300","annexe":"no",
  "caveat":"no annexe; semi; downstairs WC but no ground-floor bedroom/shower; chain free; double garage; at budget ceiling (£5k headroom); EPC/heating not stated",
  "short_desc":"Semi-detached five-bedroom house, chain free, with a 29ft lounge/dining room and a separate dining room, downstairs WC, en-suite plus family bathroom, double garage, extensive parking and a south-facing rear garden over 100ft with terrace, lawns and greenhouse. £475,000, reduced 3 Nov 2026. Council tax, EPC and heating not stated.",
  "lat":50.8330,"lng":-0.3220,"postcode":"BN15 0QZ","energy":energy("unknown","not stated","unknown","EPC and heating not stated.")},
 {"ref":"94722246","name":"Rowe Avenue, Peacehaven — 5-bed with Annexe, Ground-Floor Bed","price":450000,"price_display":"£450,000",
  "location":"Rowe Avenue, Peacehaven, East Sussex, BN10","cluster":"East Sussex","agent":"Open House Estate Agents, Peacehaven — 01273 109735","annexe":"yes",
  "caveat":"annexe = bedroom + shower room, own entrance, no kitchen mentioned; ground-floor bedroom four + bathroom; playroom/study; heating/EPC/chain/flood not stated; £30k under budget",
  "short_desc":"Five-bedroom family home with views across The Dell toward the Channel. Ground floor: living room, kitchen/dining room, a further reception room (playroom/study), laundry room, bedroom four and a bathroom. Annexe with bedroom and shower room and a separate entrance. First floor: bedroom one with en-suite, bedrooms two and three. Off-road parking for two, west-facing rear garden, council tax band D. £450,000, added 26 Oct 2026. Two floorplans and brochure.",
  "lat":50.7925,"lng":-0.0010,"postcode":"BN10","energy":energy("unknown","not stated","unknown","EPC and heating not stated.")},
 {"ref":"171155804","name":"Vale Road, Seaford — 5-bed Extended House, Ground-Floor Wet Room, Chain Free","price":475000,"price_display":"£475,000 (reduced 23 Nov 2026)",
  "location":"Vale Road, Seaford, East Sussex, BN25 3EZ","cluster":"East Sussex","agent":"Phillip Mann Estate Agents, Seaford — 01323 921614","annexe":"no",
  "caveat":"no annexe; ground-floor wet room with WC but all bedrooms upstairs; chain free; at budget ceiling (£5k headroom); EPC/heating not stated",
  "short_desc":"Extended five-bedroom house, 1,842 sq ft, chain free. Open kitchen/diner extending into a conservatory, lounge and family room with bay window and sliding glass door, ground-floor wet room with WC, shower, sink and boiler. Upstairs: five bedrooms (bedroom five a small double or office), family bathroom with bath and separate electric shower. Decking and rear garden, garage and ample parking, double glazing. £475,000, reduced 23 Nov 2026. EPC and council tax not stated.",
  "lat":50.7830,"lng":0.1100,"postcode":"BN25 3EZ","energy":energy("unknown","not stated","unknown","Main heating not specified; gas hob mentioned.")},
 {"ref":"91948023","name":"Bretts Field, Peacehaven — 6-bed Det Bungalow, Wet Room + WC","price":450000,"price_display":"Offers in excess of £450,000 (reduced 7 Sep 2026)",
  "location":"Bretts Field, Peacehaven, East Sussex, BN10","cluster":"East Sussex","agent":"Fox & Sons, Peacehaven — 01273 109881","annexe":"no",
  "caveat":"bungalow",
  "short_desc":"Detached six-bedroom bungalow on a corner plot, with a large dual-aspect lounge/diner (22'10\" x 13'5\"), kitchen, separate WC, bathroom, wet room, storage, private rear garden with new fencing and off-road parking. 'Scope to reconfigure'. Council tax band D. Offers in excess of £450,000, reduced 7 Sep 2026. EPC, heating and chain not stated.",
  "lat":50.7960,"lng":-0.0080,"postcode":"BN10","energy":energy("unknown","not stated","unknown","EPC and heating not stated.")},
 {"ref":"95640741","name":"Robinson Close, Selsey — 5-bed Det, Downstairs WC, Double Garage, EPC C","price":450000,"price_display":"Guide £450,000 (reduced 30 Nov 2026)",
  "location":"Robinson Close, Selsey, West Sussex, PO20","cluster":"West Sussex","agent":"Henry Adams, Selsey — 01243 973398","annexe":"no",
  "caveat":"no annexe; no ground-floor bedroom/shower (downstairs WC + separate study); 3-level house; EPC C; heating fuel, chain, flood not stated — Selsey is low-lying coastal, check flood zone; £30k under budget",
  "short_desc":"Detached three-level house, five bedrooms and three bathrooms, 1,612 sq ft, in a residential close in Selsey. Kitchen with adjoining utility room, living room with separate study, dining room, downstairs toilet, master bedroom with en-suite and built-in wardrobes, two family bathrooms. Double garage, off-road parking, private garden. EPC C, council tax band E. Guide £450,000, reduced 30 Nov 2026. Floorplan and brochure available. Annexe, ground-floor bedroom/shower, heating and chain not stated.",
  "lat":50.7340,"lng":-0.7900,"postcode":"PO20","energy":energy("C","listing","unknown","EPC C per listing; heating fuel not stated.")},
]
for p in NEW_PROPS:
    p.update({"rightmove_url":f"https://www.rightmove.co.uk/properties/{p['ref']}","contact_url":contact(p["ref"]),"status":"active","duplicate_refs":[],"coords_approx":True,"overall_pct":0})
NO_CHAIN = {"94190244","171155804"}

NEW_CARDS = {
 "94186755": card("94186755", STD_ANNEXE_NONE("No annexe","No annexe"),
   (3,"Ground-floor 'Bedroom Three / Office' (chalet)",True),(2,"Ground-floor bathroom has a step-in shower cubicle — not a level wet room",True),
   ("Heating","Fuel type",1,"Wall-mounted boiler + radiators; fuel not stated",False),(2,"Urban Worthing — mains drainage likely",False),
   (2,"Flood risk not stated — check EA map for BN13",False),(1,"Chain not stated",False),(2,"£30k under budget",True),(2,"Lounge + open-plan dining; no dedicated playroom",True),
   ["Any chain? Heating fuel and boiler age?","Ground-floor bathroom: could the shower be made level-access? Door widths?","Chalet roof/dormer works: building regs certificates?","Is the price flexible (guide £450k)?"],
   ["No annexe","Chalet: first-floor bedrooms reached by stairs","Fuel, chain, flood unstated; Sussex is far from the other clusters"]),
 "94190244": card("94190244", STD_ANNEXE_NONE("No annexe; double garage","No annexe"),
   (0,"No ground-floor bedroom — downstairs WC only",True),(0,"No ground-floor shower",True),
   ("Heating","Fuel type",1,"Heating not stated",False),(2,"Urban Lancing — mains drainage likely",False),(2,"Flood risk not stated — Lancing is low-lying near the Adur; check EA map",False),
   (3,"Chain free (listing)",True),(0,"£5k under £480k budget — no headroom",True),(3,"Lounge/dining 29ft + separate dining room + double garage",True),
   ["Heating fuel, boiler age, EPC?","Could the dining room become a ground-floor bedroom with a shower room? Is there space for a wet room?","Why reduced 3 Nov? Room below £475k?","Flood history (Adur valley)?"],
   ["No ground-floor bedroom or shower","At the very top of budget","EPC and heating not stated"]),
 "94722246": card("94722246",
   [("Annexe","Independent entrance",3,"Annexe has a separate entrance (listing)",True),("Annexe","Shower / wetroom",2,"Annexe shower room — level access not stated",False),
    ("Annexe","Kitchen/kitchenette",0,"Annexe described as bedroom + shower room only — no kitchen",True),("Annexe","Planning / building control",1,"Not stated",False)],
   (3,"Ground-floor bedroom four + bathroom, plus annexe bedroom",True),(2,"Ground-floor bathroom and annexe shower room — type not stated",False),
   ("Heating","Fuel type",1,"Heating not stated",False),(2,"Urban Peacehaven — mains drainage likely; check (some coastal areas septic)",False),
   (2,"Flood risk not stated — coastal cliff-top; check landslip/erosion",False),(1,"Chain not stated",False),(2,"£30k under budget",True),(3,"Living room, kitchen/dining, playroom/study, laundry room",True)
   ,["Does the annexe have a kitchenette or could it take one? Is it attached to the house (smoke separation)?","Heating fuel, boiler age, EPC?","Annexe planning/building regs?","Any chain? Drainage mains? Cliff erosion/subsidence history?"],
   ["Annexe has no kitchen","Coastal Peacehaven — check cliff erosion/landslip","Heating, EPC, chain unstated"]),
 "171155804": card("171155804", STD_ANNEXE_NONE("No annexe; extended house","No annexe"),
   (0,"All five bedrooms upstairs",True),(3,"Ground-floor wet room with WC, shower and sink confirmed",True),
   ("Heating","Fuel type",1,"Boiler in the wet room + gas hob; main heating not specified (gas likely)",False),(2,"Urban Seaford — mains drainage likely",False),
   (2,"Flood risk not stated — check EA map for BN25",False),(3,"Chain free (listing)",True),(0,"£5k under budget",True),(3,"Lounge, family room, kitchen/diner with conservatory",True),
   ["EPC, heating fuel, boiler age? (boiler in the wet room)","Could the family room become a ground-floor bedroom beside the wet room?","Is it semi-detached or detached (listing inconsistent)?","Why reduced 23 Nov? Room below £475k?"],
   ["No ground-floor bedroom","At top of budget","Listing inconsistent: semi vs 'extended detached'"]),
 "91948023": card("91948023", STD_ANNEXE_NONE("No annexe; bungalow with six bedrooms (rooms could be reconfigured)","No annexe"),
   (3,"Single-storey: all six bedrooms on the ground floor",True),(3,"Wet room listed in the room schedule",True),
   ("Heating","Fuel type",1,"Heating not stated",False),(2,"Urban Peacehaven — mains drainage likely; check",False),
   (2,"Flood risk not stated — coastal; check erosion/landslip",False),(1,"Chain not stated",False),(2,"£30k under budget at offers over £450k",True),(2,"One large lounge/diner; a spare bedroom could be a second living room",True),
   ["Heating fuel, boiler age, EPC?","Any chain? Why reduced 7 Sep?","Can internal walls be reconfigured to create a second sitting room?","Drainage and any cliff erosion/subsidence?"],
   ["One reception room","EPC, heating, chain unstated"]),
 "95640741": card("95640741", STD_ANNEXE_NONE("No annexe; double garage could be converted (planning)","No annexe"),
   (0,"No ground-floor bedroom listed — study (1.9x2.3m) is too small; bedrooms on upper floors of a three-level house",True),(0,"No ground-floor shower — downstairs toilet only",True),
   ("Heating","Fuel type",1,"Heating not stated — mains gas likely; confirm",False),(2,"Selsey — mains drainage likely; confirm",False),
   (1,"Flood risk not stated — Selsey is low-lying coastal; check EA flood map and surface-water risk",False),(1,"Chain not stated",False),(2,"£30k under budget",True),(3,"Living room, dining room and separate study plus utility",True),
   ["Any chain? Heating fuel and boiler age?","Could the dining room or garage become a ground-floor bedroom with a shower room? Planning?","Flood zone / surface-water history for Selsey (EA flood map)?","Why reduced 30 Nov? Room below £450k?"],
   ["No ground-floor bedroom/shower","Coastal flood risk to check","Heating, chain unstated"])
}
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
