#!/usr/bin/env python3
"""
add_batch_dec09.py — add 7 South Wales listings (batch of 9 Dec 2026)

Run from the repo root, AFTER `git pull`:
    python add_batch_dec09.py

Safe to re-run: anything already present (by Rightmove ref, or listed in any
existing property's duplicate_refs) is skipped. Only ADDS entries — it never
changes or overwrites existing properties or scorecards.

Adds, per property:
  - data/properties.json   one entry (status 'active')
  - data/scorecards.json   the 14 standard items + questions + red flags
                           (Energy / Neighbourhood items are deliberately NOT
                           added — energy_assessment.py and
                           neighbourhood_quality.py add those themselves)
  - data/notes.json        chainStatus 'no_chain' for the three confirmed
                           no-chain listings (drives the pill + rank bonus)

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
NEW_PROPS = [
    {"ref": "94082046", "name": "Cook Rees Avenue, Neath — 5-bed Det EPC B",
     "price": 425000, "price_display": "£425,000",
     "location": "Neath, SA11", "cluster": "South Wales",
     "agent": "Astleys, Neath",
     "annexe": "potential",
     "caveat": "no annexe; 3-storey layout; council tax band F; ground-floor playroom could be 6th bed; chain/heating/drainage unconfirmed",
     "short_desc": "Executive 5-bed detached over three floors in Neath, freehold, EPC B. Ground-floor playroom could serve as a sixth bedroom; summer house with electricity, shed and wood store in an enclosed rear garden with larger-than-average plot. Combi boiler, radiators and a log burner in the lounge. Council tax band F (£3,671/yr). No annexe.",
     "lat": 51.6545, "lng": -3.7975, "postcode": "SA11 1JU",
     "energy": energy("B", "listing", "gas", "EPC B per listing — good insulation. Combi boiler + gas hob suggests mains gas; confirm.")},

    {"ref": "89760711", "name": "Kings Road, Llandybie — 5-bed Det, multigen layout",
     "price": 475000, "price_display": "OIRO £475,000",
     "location": "Llandybie, Ammanford, SA18", "cluster": "South Wales",
     "agent": "John Francis, Ammanford",
     "annexe": "potential",
     "caveat": "TOP OF BUDGET (£5k headroom); no annexe; EPC/heating/drainage unknown; marketed for multigenerational living",
     "short_desc": "5-bed detached freehold in Llandybie, pitched by the agent as suited to multigenerational living. Gallery landing, downstairs bathroom, principal suite with en-suite and private balcony, 'lateral living' tag. Gated off-road parking, detached garage, enclosed rear garden, on a quiet no-through road. Council tax band E. No separate annexe.",
     "lat": 51.8190, "lng": -3.9900, "postcode": "SA18 2TL",
     "energy": energy(note="EPC not stated on listing; heating/fuel not stated.")},

    {"ref": "172469471", "name": "Wernoleu Road, Betws — 5-bed Det w/ Heated Pool",
     "price": 425000, "price_display": "OIRO £425,000 (reduced)",
     "location": "Betws, Ammanford, SA18", "cluster": "South Wales",
     "agent": "John Francis, Ammanford",
     "annexe": "potential",
     "caveat": "no annexe; heated swimming pool (running cost/safety); only 2 bathrooms; reduced Feb 2026; EPC/drainage unknown",
     "short_desc": "5-bed detached freehold near Ammanford, reduced in February 2026. Flexible layout with a study usable as a fifth bedroom, level access and wide doorways, vaulted principal bedroom with en-suite. Heated swimming pool with south-facing countryside views, large driveway and a 6.4m x 4.9m detached garage. Gas combi boiler. Council tax band E.",
     "lat": 51.7790, "lng": -3.9800, "postcode": "SA18 2JL",
     "energy": energy(fuel="gas", note="Gas combi boiler stated in listing (mains vs LPG not stated). EPC not stated.")},

    {"ref": "92086398", "name": "Lon Bedwen, Sketty — 5-bed Det No Chain",
     "price": 325000, "price_display": "OIRO £325,000",
     "location": "Sketty, Swansea, SA2", "cluster": "South Wales",
     "agent": "Yopa (online agent)",
     "annexe": "potential",
     "caveat": "no annexe; EPC/heating unknown; agent says 'scope' for improvement; cheapest 5-bed; no onward chain",
     "short_desc": "5-bed detached freehold in Sketty, Swansea, no onward chain, listed August 2026. Two reception rooms, ground-floor shower room, family bathroom, driveway, single detached garage and a good-sized lawned rear garden. Close to Swansea University and Singleton Hospital. £155k under budget, leaving plenty of room for works.",
     "lat": 51.6160, "lng": -3.9850, "postcode": "SA2 9ES",
     "energy": energy(note="EPC and heating not stated; gas hob and radiators mentioned.")},

    {"ref": "94729737", "name": "Quarry Road, Treboeth — 5-bed Det Needs Modernising",
     "price": 375000, "price_display": "£375,000",
     "location": "Treboeth, Swansea, SA5", "cluster": "South Wales",
     "agent": "Purplebricks (Swansea)",
     "annexe": "potential",
     "caveat": "NEEDS MODERNISATION throughout; no annexe; EPC tbc; no chain",
     "short_desc": "5-bed detached freehold in Treboeth, Swansea, no chain, listed October 2026. Three reception rooms, island kitchen, utility, ground-floor WC, en-suite to the main bedroom. Extensive gardens with mature trees, driveway and detached garage. Seller describes it as needing updating throughout. Council tax band D. £105k under budget to fund works.",
     "lat": 51.6555, "lng": -3.9590, "postcode": "SA5 9DJ",
     "energy": energy(epc="unknown", src="listing (tbc)", note="EPC 'tbc' on listing; heating not stated. Needs modernisation — budget for full energy upgrade.")},

    {"ref": "92528316", "name": "Gwydr Place, Loughor — 5-bed End-Terrace, Estuary Views",
     "price": 399995, "price_display": "£399,995",
     "location": "Loughor, Swansea, SA4", "cluster": "South Wales",
     "agent": "Number One Real Estate",
     "annexe": "potential",
     "caveat": "END-TERRACE (not detached); estuary location — check flood map; EPC E; broadband unknown; no annexe",
     "short_desc": "5-bed, 4-bath end-of-terrace freehold (2,088 sq ft) in Loughor with Loughor Estuary views. Three reception rooms, private garden, parking for several cars and a substantial garage with rear access. EPC E, council tax band D. Listing says mains services are connected but broadband availability is unknown. The only listing in this batch that states a floor area.",
     "lat": 51.6600, "lng": -4.0830, "postcode": "SA4 6TW",
     "energy": energy("E", "listing", "unknown", "EPC E per listing — insulation upgrades likely needed. Heating not stated.")},

    {"ref": "92461308", "name": "Y Llanerch, Pontlliw — 5-bed Modern Det EPC C No Chain",
     "price": 450000, "price_display": "Offers over £450,000",
     "location": "Pontlliw, Swansea, SA4", "cluster": "South Wales",
     "agent": "eXp UK (Wales)",
     "annexe": "potential",
     "caveat": "no annexe; 3 floors (4 beds on top floor); offers over £450k; no onward chain",
     "short_desc": "Modern 5-bed detached on a walled corner plot in Pontlliw, over three floors, no onward chain, EPC C. Three reception rooms, granite kitchen, principal bedroom with en-suite and dressing area, 4 bathrooms in total. Double garage (electric shutters, EV charger) currently used as hobby space; south-facing low-maintenance rear garden. Combi boiler. Council tax band F.",
     "lat": 51.6930, "lng": -4.0095, "postcode": "SA4 9DR",
     "energy": energy("C", "listing", "gas", "EPC C per listing. Combi boiler + gas hob + gas fire suggests mains gas; confirm.")},
]
for p in NEW_PROPS:
    p.update({"rightmove_url": f"https://www.rightmove.co.uk/properties/{p['ref']}",
              "contact_url": contact(p["ref"]), "status": "active",
              "duplicate_refs": [], "coords_approx": True, "overall_pct": 0})

NO_CHAIN = {"92086398", "94729737", "92461308"}

# ---------------------------------------------------------------------------
# Scorecards — the 14 standard items
# ---------------------------------------------------------------------------
STD_ANNEXE = lambda note, plan: [
    ("Annexe", "Independent entrance", 0, note, True),
    ("Annexe", "Shower / wetroom", 0, "No annexe", True),
    ("Annexe", "Kitchen/kitchenette", 0, "No annexe", True),
    ("Annexe", "Planning / building control", 0, plan, False),
]


def card(ref, annexe_note, plan_note, bed, shower, fuel, drain, flood, chain, budget, play,
         questions, red_flags, listed_note="No mention of listed status in listing"):
    items = STD_ANNEXE(annexe_note, plan_note) + [
        ("Mobility", "Ground floor bedroom", *bed, True),
        ("Mobility", "Walk-in shower / wetroom", *shower, True),
        fuel,
        ("Drainage", "Drainage type", *drain, False),
        ("Connectivity", "Broadband", 2, "Not yet checked — update_broadband.py scores this from Ofcom data", False),
        ("Risk", "Flood risk", *flood, False),
        ("Risk", "Listed building", 3, listed_note, False),
        ("Transaction", "Chain", *chain),
        ("Transaction", "Budget headroom", *budget, True),
        ("Space", "Play room", *play, True),
    ]
    scores = [{"cat": c, "label": l, "score": s, "note": n, "resolved": r} for c, l, s, n, r in items]
    return {"ref": ref, "overall_pct": round(sum(s["score"] for s in scores) / (len(scores) * 3) * 100),
            "scores": scores, "questions": questions, "red_flags": red_flags}


MINING_Q = "Order a Coal Authority mining search — South Wales mining legacy (check for entrances, shafts, hazard call-outs)"
FLOOD_NRW = "Not yet checked — check Natural Resources Wales flood map for {pc}"

NEW_CARDS = {
 "94082046": card("94082046",
    "No annexe. Ground-floor playroom + summer house (with electricity) are the nearest candidates for separate use.",
    "No annexe; conversion of playroom/summer house would need planning/building control",
    (2, "Ground-floor playroom could serve as a 6th bedroom per listing — confirm size and access"),
    (0, "Downstairs cloakroom only — no ground-floor shower mentioned"),
    ("Heating", "Fuel type", 2, "Combi boiler + gas hob + log burner — mains gas very likely; confirm", False),
    (2, "Suburban Neath — mains drainage very likely; not confirmed"),
    (2, FLOOD_NRW.format(pc="SA11 1JU")),
    (1, "Chain status not confirmed", False),
    (2, "£55k under £480k budget — some scope", ),
    (3, "Dedicated ground-floor playroom + summer house + 5 beds"),
    ["Confirm chain status", "Could the playroom take a ground-floor shower room (6th bedroom / mum's room)?",
     "Confirm mains gas, drainage and broadband for SA11 1JU", MINING_Q, "Council tax band F (£3,671/yr) — confirm"],
    ["No annexe", "Three-storey layout — stairs are a mobility issue for mum", "Council tax band F is high"]),

 "89760711": card("89760711",
    "No annexe in listing — agent markets it as 'ideal for multigenerational living'; ask what separation is actually possible.",
    "No annexe; any separation would need building control/planning",
    (1, "Flexible layout + 'lateral living' tag — confirm a ground-floor bedroom"),
    (1, "Downstairs bathroom (type not stated) — check for level-access shower"),
    ("Heating", "Fuel type", 0, "Heating type not stated", False),
    (0, "Village — mains drainage likely but not confirmed"),
    (2, FLOOD_NRW.format(pc="SA18 2TL")),
    (1, "Chain status not confirmed", False),
    (0, "£475k OIRO — only £5k under £480k budget; no room for works"),
    (2, "Five bed + flexible rooms; no dedicated playroom named"),
    ["What makes it 'multigenerational' — any separate living space or entrance?", "EPC rating, heating fuel, drainage type?",
     "Will vendor accept below £475k?", "Confirm broadband for SA18 2TL", MINING_Q],
    ["At the very top of budget — no headroom", "No annexe", "EPC, heating and drainage all unknown"]),

 "172469471": card("172469471",
    "No annexe. Detached garage (6.4m x 4.88m, c.31 m²) is a possible conversion candidate.",
    "No annexe; garage conversion would need planning/building control",
    (2, "Study can serve as 5th bedroom; level access, wide doorways and 'lateral living' tagged — confirm layout"),
    (1, "Walk-in shower not confirmed; 2 bathrooms (principal en-suite is upstairs)"),
    ("Heating", "Fuel type", 3, "Gas combi boiler stated, radiators throughout (mains vs LPG not stated — confirm)", True),
    (2, "Built-up Ammanford/Betws area — mains drainage very likely; not confirmed"),
    (2, FLOOD_NRW.format(pc="SA18 2JL")),
    (1, "Chain status not confirmed", False),
    (2, "£55k under budget; reduced Feb 2026 — may be room to negotiate"),
    (2, "Five bed + study + dining; heated pool is a draw for kids"),
    ["Pool: age, condition, heating type, annual running and maintenance cost, insurance implications?",
     "Why was it reduced and how long has it been on the market?", "EPC rating?", "Confirm drainage and broadband for SA18 2JL", MINING_Q],
    ["Heated swimming pool — running costs, maintenance and child-safety considerations", "No annexe", "Only 2 bathrooms for 5 beds"]),

 "92086398": card("92086398",
    "No annexe. Single detached garage only.",
    "No annexe; garage is single — limited conversion potential",
    (1, "Two receptions — one could serve as ground-floor bedroom; confirm"),
    (2, "Ground-floor shower room confirmed; level access not confirmed"),
    ("Heating", "Fuel type", 1, "Radiators + gas hob mentioned — mains gas likely; boiler type/age not stated", False),
    (2, "Suburban Sketty — mains drainage very likely; not confirmed"),
    (2, FLOOD_NRW.format(pc="SA2 9ES")),
    (3, "No onward chain", True),
    (3, "£155k under budget — large scope for works or extension"),
    (2, "Five bed + two receptions; no dedicated playroom"),
    ["EPC rating and heating system/age?", "Condition — agent mentions 'scope'; what needs doing?",
     "Council tax band?", "Confirm broadband for SA2 9ES", MINING_Q],
    ["No annexe", "Single garage only", "EPC and heating unknown; likely dated (agent says there is 'scope')"]),

 "94729737": card("94729737",
    "No annexe. Detached garage + extensive gardens — outbuilding/annexe would need planning.",
    "No annexe; any garage conversion or new build in garden needs planning",
    (1, "Three receptions — one could serve as ground-floor bedroom; confirm"),
    (0, "Ground-floor WC only — no ground-floor shower"),
    ("Heating", "Fuel type", 0, "Heating type not stated", False),
    (2, "Urban Swansea — mains drainage very likely; not confirmed"),
    (2, FLOOD_NRW.format(pc="SA5 9DJ")),
    (3, "No ongoing chain", True),
    (3, "£105k under budget — excellent scope for modernisation works"),
    (3, "Three receptions + utility — multiple spare rooms"),
    ["Survey priorities: wiring, heating, roof, windows, damp?", "EPC rating (listing says 'tbc') and heating type?",
     "Get quotes for full modernisation before offering", "Confirm broadband for SA5 9DJ", MINING_Q],
    ["Needs modernisation throughout — budget for substantial works", "No annexe", "EPC unconfirmed"]),

 "92528316": card("92528316",
    "No annexe. Substantial garage with rear entrance — conversion candidate.",
    "No annexe; garage conversion would need planning/building control",
    (1, "Three reception rooms — one could serve as ground-floor bedroom; confirm"),
    (1, "5 bed / 4 bath — ground-floor facilities not stated"),
    ("Heating", "Fuel type", 0, "Heating type not stated; EPC E suggests poorer efficiency", False),
    (2, "Listing says mains services connected; drainage not specifically stated"),
    (1, "Estuary-side location (Loughor Estuary views) — check NRW flood map urgently for SA4 6TW"),
    (1, "Chain status not confirmed", False),
    (3, "£80k under budget — good scope for works"),
    (3, "Three reception rooms (agent suggests office/playroom/cinema)"),
    ["Check NRW flood map + coastal exposure for SA4 6TW", "Heating system and age?", "Broadband — listing says unknown, check Ofcom",
     "How many floors / any steps to the garden?", MINING_Q],
    ["END-TERRACE — the only non-detached property in this batch; shared wall", "EPC E — insulation/heating upgrade likely", "Estuary location — flood and exposure checks needed"]),

 "92461308": card("92461308",
    "No annexe. Double garage (electric shutters, EV charger) used as hobby space — conversion candidate.",
    "No annexe; garage conversion would need planning/building control",
    (1, "Three ground-floor receptions — one could serve as bedroom; principal suite is upstairs"),
    (1, "Walk-in shower not confirmed (4 bathrooms incl. en-suites)"),
    ("Heating", "Fuel type", 2, "Combi boiler + gas hob + gas fire — mains gas very likely; confirm", False),
    (0, "Village — mains drainage likely but not confirmed"),
    (2, FLOOD_NRW.format(pc="SA4 9DR")),
    (3, "No onward chain", True),
    (2, "£30k under budget at offers over £450k — some scope"),
    (3, "Three receptions + garage used as hobby space"),
    ["Confirm mains gas and drainage", "Is there any scope to accept below £450k?", "Confirm broadband for SA4 9DR", MINING_Q],
    ["Three floors — four of the bedrooms are on the top floor; stairs for mum", "No annexe", "Offers over £450k — limited headroom if it goes above"]),
}

# ---------------------------------------------------------------------------
# Merge
# ---------------------------------------------------------------------------
props = json.loads(PROPS_F.read_text(encoding="utf-8"))
scorecards = json.loads(SC_F.read_text(encoding="utf-8"))
notes = json.loads(NOTES_F.read_text(encoding="utf-8")) if NOTES_F.exists() else None

existing_refs = {str(p["ref"]) for p in props}
dup_refs = {str(d) for p in props for d in p.get("duplicate_refs", [])}
streets = {p["name"].split(" — ")[0].split(",")[0].lower(): p["name"] for p in props}

next_rank = max((p.get("rank", 0) for p in props), default=0) + 1
added = []
for p in NEW_PROPS:
    ref = p["ref"]
    if ref in existing_refs or ref in dup_refs:
        print(f"  SKIP {ref} — already in properties.json ({p['name']})")
        continue
    street = p["name"].split(" — ")[0].split(",")[0].lower()
    if street in streets:
        print(f"  NOTE {ref}: same street name as existing '{streets[street]}' — check it isn't a duplicate")
    card_ = NEW_CARDS[ref]
    p["rank"] = next_rank
    p["overall_pct"] = card_["overall_pct"]
    next_rank += 1
    props.append(p)
    if ref not in scorecards:
        scorecards[ref] = card_
    if notes is not None and ref in NO_CHAIN:
        notes.setdefault("chainStatus", {}).setdefault(ref, "no_chain")
    added.append(p)
    print(f"  ADD  {ref}  {p['name']}  — scorecard {card_['overall_pct']}%")

if added:
    PROPS_F.write_text(json.dumps(props, indent=2, ensure_ascii=False), encoding="utf-8")
    SC_F.write_text(json.dumps(scorecards, indent=2, ensure_ascii=False), encoding="utf-8")
    if notes is not None:
        NOTES_F.write_text(json.dumps(notes, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\nDone. Added {len(added)} propert{'y' if len(added) == 1 else 'ies'}. "
      f"Total: {len(props)} properties, {len(scorecards)} scorecards.")
if added:
    print("Next: see the run order — update_broadband, energy_assessment, neighbourhood_quality, images, comps, allotments.")
