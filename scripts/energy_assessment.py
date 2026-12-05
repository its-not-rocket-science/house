#!/usr/bin/env python3
"""
energy_assessment.py
--------------------
For each active property not yet energy-assessed, fetches the EPC rating from
the Energy Performance of Buildings Register (DLUHC API, free, no key needed)
and writes four 'Energy' scorecard items:

  - Heating fuel / system   0=oil/LPG/electric resistance  1=mains gas  2=gas+solar/ASHP ready  3=ASHP/GSHP/heat pump
  - Solar viability         0=poor (listed/flat/obscured)  1=moderate   2=good  3=excellent/already installed
  - EPC insulation rating   0=G  1=E-F  2=D  3=A-C
  - Net upgrade cost        0=>£18k  1=£12-18k  2=£6-12k  3=<£6k (after BUS grant where applicable)

Also updates the property's `energy` block in properties.json.

Sources:
  - epc.opendatacommunities.org  — EPC register (England & Wales, free, no key)
  - Heuristics from property description + existing scorecard notes

Incremental: skips properties already having ANY 'Energy' scorecard item,
unless --force is passed.

Usage:
  python3 scripts/energy_assessment.py
  python3 scripts/energy_assessment.py --force
  python3 scripts/energy_assessment.py --ref 170609783
  python3 scripts/energy_assessment.py --dry-run
"""

import json
import re
import sys
import time
import argparse
from pathlib import Path

try:
    import requests
except ImportError:
    print("ERROR: requests not installed.  pip install requests --break-system-packages")
    sys.exit(1)

# ---------------------------------------------------------------------------
REPO_ROOT       = Path(__file__).resolve().parent.parent
PROPERTIES_FILE = REPO_ROOT / "data" / "properties.json"
SCORECARDS_FILE = REPO_ROOT / "data" / "scorecards.json"

BUS_GRANT = 7500   # Boiler Upgrade Scheme grant (£) for ASHP

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "house-search-tool/1.0 (private research)",
    "Accept": "application/json",
})


# ---------------------------------------------------------------------------
# EPC lookup — DLUHC Open Data Communities
# ---------------------------------------------------------------------------

def lookup_epc(postcode: str) -> dict | None:
    """
    Query the EPC register for a postcode.
    Returns the most recent EPC record dict, or None.
    API: https://epc.opendatacommunities.org/docs/api/domestic
    No API key required for the open endpoint.
    """
    pc = postcode.replace(" ", "").upper()
    url = f"https://epc.opendatacommunities.org/api/v1/domestic/search"
    params = {"postcode": pc, "size": 10}
    try:
        r = SESSION.get(url, params=params, timeout=20)
        if r.status_code == 404:
            return None
        r.raise_for_status()
        rows = r.json().get("rows", [])
        if not rows:
            return None
        # Sort by inspection date descending, pick most recent
        rows.sort(key=lambda x: x.get("inspection-date", ""), reverse=True)
        return rows[0]
    except Exception as e:
        print(f"    EPC API error: {e}")
        return None


# ---------------------------------------------------------------------------
# Score helpers
# ---------------------------------------------------------------------------

def score_fuel(fuel: str, description: str = "") -> tuple[int, str]:
    """
    Returns (score 0-3, note).
    0 = oil / LPG / electric resistance (most expensive / highest carbon)
    1 = mains gas
    2 = mains gas + solar already / ASHP-ready indication
    3 = ASHP / GSHP / heat pump already installed
    """
    f = fuel.lower()
    d = description.lower()

    # Already has heat pump
    if any(x in f or x in d for x in ["heat pump", "ashp", "gshp", "air source", "ground source"]):
        return 3, "Heat pump confirmed ✓ — excellent low-carbon setup"

    # Gas with solar
    if ("gas" in f) and any(x in d for x in ["solar panel", "pv panel", "photovoltaic"]):
        return 2, "Mains gas + solar panels — good position; ASHP upgrade viable"

    # Mains gas
    if "gas" in f and "lpg" not in f:
        return 1, "Mains gas — manageable; ASHP upgrade possible (BUS grant £7,500)"

    # Electric resistance (storage heaters, panel heaters)
    if "electric" in f and not any(x in f for x in ["heat pump", "ashp"]):
        return 0, "Electric resistance heating — expensive to run; ASHP upgrade high priority"

    # Oil / LPG / both
    if any(x in f for x in ["oil", "lpg", "liquid petroleum"]):
        return 0, f"{fuel} — expensive fossil fuel; ASHP upgrade high priority"

    # Unknown
    return 0, f"Fuel type unknown ({fuel}) — confirm with agent"


def score_solar(prop: dict, existing_energy: dict) -> tuple[int, str]:
    """
    Returns (score 0-3, note).
    3 = solar already installed
    2 = detached / good roof / no constraints
    1 = semi-detached or uncertainty
    0 = listed building / flat / no suitable roof
    """
    desc  = (prop.get("full_desc", "") + " " + prop.get("short_desc", "")).lower()
    name  = prop.get("name", "").lower()
    viab  = existing_energy.get("solar_viability", "")

    if any(x in desc for x in ["solar panel", "pv panel", "photovoltaic", "feed-in tariff"]):
        return 3, "Solar panels already installed — no cost required ✓"

    if "listed" in desc or "grade ii" in desc or "grade i" in desc:
        return 0, "Listed building — solar panels likely need Listed Building Consent"

    if viab == "excellent":
        return 3, existing_energy.get("solar_notes", "Excellent solar viability confirmed")
    if viab == "good":
        return 2, existing_energy.get("solar_notes", "Good solar viability — detached/suitable roof")
    if viab == "moderate":
        return 1, existing_energy.get("solar_notes", "Moderate solar viability")
    if viab == "poor":
        return 0, existing_energy.get("solar_notes", "Poor solar viability")

    # Heuristic from property type
    prop_type = name + " " + desc
    if any(x in prop_type for x in ["detached", "farmhouse", "bungalow", "cottage", "farm"]):
        return 2, "Good solar viability — detached/suitable roof"
    if any(x in prop_type for x in ["semi-detached", "semi detached", "terraced", "terrace"]):
        return 1, "Moderate solar viability — semi-detached or terraced"
    return 2, "Solar viability — detached/suitable roof assumed; confirm at survey"


def score_epc(epc_rating: str) -> tuple[int, str]:
    """
    Returns (score 0-3, note).
    3 = A, B, C  (good insulation)
    2 = D        (average — adequate for heat pump)
    1 = E, F     (below average — upgrade recommended)
    0 = G        (very poor — major works needed)
    """
    if not epc_rating:
        return 1, "EPC unknown — no record found"
    r = epc_rating.upper().strip()
    if r in ("A", "B", "C"):
        return 3, f"EPC {r} — good insulation ✓"
    if r == "D":
        return 2, f"EPC D — average — adequate for heat pump"
    if r in ("E", "F"):
        return 1, f"EPC {r} — below average; insulation upgrades recommended before ASHP"
    if r == "G":
        return 0, f"EPC G — poor insulation; significant works needed"
    return 1, f"EPC {r} — rating uncertain; check register"


def score_upgrade_cost(solar_cost: int, ashp_net_cost: int) -> tuple[int, str]:
    """
    Returns (score 0-3, note) based on combined net cost.
    3 = <£6k
    2 = £6k-12k
    1 = £12k-18k
    0 = >£18k
    """
    total = solar_cost + ashp_net_cost
    if total < 6000:
        return 3, f"Solar ~£{solar_cost:,} + ASHP net ~£{ashp_net_cost:,} = ~£{total:,} — excellent position"
    if total < 12000:
        return 2, f"Solar ~£{solar_cost:,} + ASHP net ~£{ashp_net_cost:,} = ~£{total:,} combined"
    if total < 18000:
        return 1, f"Solar ~£{solar_cost:,} + ASHP net ~£{ashp_net_cost:,} = ~£{total:,} combined"
    return 0, f"Solar ~£{solar_cost:,} + ASHP net ~£{ashp_net_cost:,} = ~£{total:,} — significant investment"


# ---------------------------------------------------------------------------
# Solar cost estimation by property type
# ---------------------------------------------------------------------------

def estimate_solar_cost(prop: dict, existing_energy: dict) -> int:
    """Rough solar install cost (£) based on property size/type."""
    if existing_energy.get("solar_cost_est"):
        return existing_energy["solar_cost_est"]
    desc = (prop.get("full_desc", "") + prop.get("name", "")).lower()
    # Larger rural/farmhouse properties get bigger arrays
    if any(x in desc for x in ["farmhouse", "farm", "5 bed", "5-bed", "6 bed"]):
        return 10000
    if any(x in desc for x in ["4 bed", "4-bed"]):
        return 9000
    return 8000


def estimate_ashp_net_cost(fuel: str, existing_energy: dict) -> int:
    """Rough ASHP net cost after BUS grant (£)."""
    if existing_energy.get("ashp_net_cost_est"):
        return existing_energy["ashp_net_cost_est"]
    # Oil/LPG: higher install cost (larger system often needed), offset by BUS
    if any(x in fuel.lower() for x in ["oil", "lpg"]):
        return 6500
    # Gas: moderate
    if "gas" in fuel.lower():
        return 5000
    # Electric resistance: typically straightforward swap
    return 4500


# ---------------------------------------------------------------------------
# Main assessment logic for one property
# ---------------------------------------------------------------------------

def assess_property(prop: dict, scorecard: dict, dry_run: bool = False) -> bool:
    """
    Assess energy for one property. Returns True if changes were made.
    """
    ref  = prop["ref"]
    name = prop.get("name", ref)
    pc   = prop.get("postcode", "")

    print(f"\n  {name} ({ref})")

    existing_energy = prop.get("energy", {})
    fuel = existing_energy.get("fuel", "unknown")
    epc  = existing_energy.get("epc", "?")

    # --- EPC lookup from register if not confirmed ---
    if epc in ("?", "", None, "unknown") and pc:
        print(f"    Looking up EPC for {pc}…")
        epc_record = lookup_epc(pc)
        time.sleep(1.0)
        if epc_record:
            epc = epc_record.get("current-energy-rating", epc)
            print(f"    EPC from register: {epc}")
            if not dry_run:
                existing_energy["epc"] = epc
                existing_energy["epc_source"] = "EPC register"
                # Also try to get fuel from EPC record
                main_fuel = epc_record.get("main-fuel", "")
                if main_fuel and fuel in ("unknown", "", None):
                    # Normalise EPC fuel description
                    mf = main_fuel.lower()
                    if "gas" in mf:
                        fuel = "gas"
                    elif "oil" in mf:
                        fuel = "oil"
                    elif "lpg" in mf:
                        fuel = "lpg"
                    elif "electric" in mf:
                        fuel = "electric resistance"
                    elif "heat pump" in mf or "air source" in mf:
                        fuel = "heat pump"
                    elif "biomass" in mf or "wood" in mf:
                        fuel = "biomass"
                    else:
                        fuel = main_fuel
                    existing_energy["fuel"] = fuel
                    print(f"    Fuel from EPC: {fuel}")
        else:
            print(f"    No EPC record found for {pc}")

    # --- Fuel fallback from description ---
    if fuel in ("unknown", "", None):
        desc = (prop.get("full_desc", "") + prop.get("short_desc", "")).lower()
        if any(x in desc for x in ["heat pump", "air source", "ashp"]):
            fuel = "heat pump"
        elif "solar panel" in desc and "gas" in desc:
            fuel = "gas+solar"
        elif "mains gas" in desc or "gas central" in desc or "gas ch" in desc:
            fuel = "gas"
        elif "oil" in desc and "lpg" in desc:
            fuel = "oil/LPG"
        elif "oil" in desc and "central heat" in desc:
            fuel = "oil"
        elif "lpg" in desc:
            fuel = "lpg"
        elif "electric" in desc and "storage heat" in desc:
            fuel = "electric resistance"
        elif "wood burner" in desc or "log burner" in desc:
            fuel = "biomass/log"
        else:
            fuel = "unknown"
        if fuel != "unknown":
            print(f"    Fuel inferred from description: {fuel}")
            if not dry_run:
                existing_energy["fuel"] = fuel

    # --- Score each dimension ---
    desc = prop.get("full_desc", "") + " " + prop.get("short_desc", "")
    fuel_score,   fuel_note   = score_fuel(fuel, desc)
    solar_score,  solar_note  = score_solar(prop, existing_energy)
    epc_score,    epc_note    = score_epc(epc)

    solar_cost    = estimate_solar_cost(prop, existing_energy)
    ashp_net_cost = estimate_ashp_net_cost(fuel, existing_energy)

    # If solar already installed, its cost is £0
    if solar_score == 3 and "already installed" in solar_note:
        solar_cost = 0

    upgrade_score, upgrade_note = score_upgrade_cost(solar_cost, ashp_net_cost)

    print(f"    EPC: {epc}  fuel: {fuel}")
    print(f"    fuel_score={fuel_score}  solar_score={solar_score}  epc_score={epc_score}  upgrade_score={upgrade_score}")

    if dry_run:
        print(f"    [dry-run] would write scores above")
        return False

    # --- Write energy scores to scorecard ---
    scores = scorecard.get("scores", [])
    # Remove any existing Energy scores (in case of re-run)
    scores = [s for s in scores if s.get("cat") != "Energy"]

    scores.append({"cat": "Energy", "label": "Heating fuel / system",
                   "score": fuel_score, "note": fuel_note, "resolved": True})
    scores.append({"cat": "Energy", "label": "Solar viability",
                   "score": solar_score, "note": solar_note, "resolved": True})
    scores.append({"cat": "Energy", "label": "EPC insulation rating",
                   "score": epc_score, "note": epc_note, "resolved": True})
    scores.append({"cat": "Energy", "label": "Net upgrade cost (solar + heat pump)",
                   "score": upgrade_score, "note": upgrade_note, "resolved": True})

    scorecard["scores"] = scores

    # --- Update energy block on property ---
    if not existing_energy.get("solar_cost_est"):
        existing_energy["solar_cost_est"] = solar_cost
    if not existing_energy.get("ashp_net_cost_est"):
        existing_energy["ashp_net_cost_est"] = ashp_net_cost
    existing_energy.setdefault("ashp_bus_eligible", True)
    prop["energy"] = existing_energy

    return True


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Energy assessment for all un-assessed properties")
    parser.add_argument("--force",   action="store_true", help="Re-assess even if Energy scores exist")
    parser.add_argument("--ref",     help="Only process this single property ref")
    parser.add_argument("--dry-run", action="store_true", help="Print scores but don't write files")
    args = parser.parse_args()

    props      = json.loads(PROPERTIES_FILE.read_text(encoding="utf-8"))
    scorecards = json.loads(SCORECARDS_FILE.read_text(encoding="utf-8"))

    to_process = []
    skipped    = []

    for p in props:
        ref = p["ref"]
        if args.ref and ref != args.ref:
            continue
        if p.get("status") == "deleted":
            continue
        sc = scorecards.get(ref, {"ref": ref, "overall_pct": 0, "scores": []})
        has_energy = any(s.get("cat") == "Energy" for s in sc.get("scores", []))
        if has_energy and not args.force:
            skipped.append(ref)
        else:
            to_process.append((p, sc))

    print(f"Energy assessment — {len(to_process)} to assess, {len(skipped)} already done (skip).")
    if skipped:
        print(f"  Skipped: {', '.join(skipped)}")

    if not to_process:
        print("Nothing to do.")
        return

    changed = 0
    for prop, sc in to_process:
        ref = prop["ref"]
        scorecards.setdefault(ref, sc)
        did_change = assess_property(prop, sc, dry_run=args.dry_run)
        if did_change:
            changed += 1
            scorecards[ref] = sc
        time.sleep(0.5)

    if not args.dry_run and changed:
        PROPERTIES_FILE.write_text(json.dumps(props, indent=2, ensure_ascii=False), encoding="utf-8")
        SCORECARDS_FILE.write_text(json.dumps(scorecards, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nSaved. {changed} properties updated.")
        print("\nNext steps:")
        print("  git add data/properties.json data/scorecards.json")
        print("  git commit -m \"energy: assess all un-assessed properties\"")
        print("  git push")
    elif args.dry_run:
        print(f"\n[dry-run] {changed} would have been updated.")
    else:
        print("No changes.")


if __name__ == "__main__":
    main()
